terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.16"
    }
  }
}

provider "azurerm" {
  features {}

  # Servicios de Azure que hay que activar en la suscripción la primera vez
  resource_providers_to_register = [
    "Microsoft.App",     # las cajas
    "Microsoft.Storage", # el almacén
  ]
}

# El canal de ntfy funciona como una contraseña, así que no se escribe aquí.
# Está en terraform.tfvars, un archivo que solo existe en mi PC
variable "canal_ntfy" {
  type      = string
  sensitive = true # para que Terraform no lo enseñe en pantalla

  validation {
    condition     = can(regex("^[A-Za-z0-9_-]{20,64}$", var.canal_ntfy))
    error_message = "El canal solo lleva letras, números y guiones, y tiene entre 20 y 64."
  }
}

# Cuándo avisar: más de estos minutos de media, durante estas lecturas seguidas
variable "limite_minutos" {
  type    = number
  default = 15
}

variable "lecturas_seguidas" {
  type    = number
  default = 3
}

locals {
  region = "spaincentral" # centro de datos en Madrid

  # Dirección y clave del almacén. Terraform la saca de Azure, yo no la escribo
  conexion = azurerm_storage_account.almacen.primary_connection_string
}

resource "azurerm_resource_group" "rodalies" {
  name     = "rodalies-terraform"
  location = local.region
}

resource "azurerm_storage_account" "almacen" {
  name                     = "rodaliestfpau210077" # tiene que ser único en todo Azure
  resource_group_name      = azurerm_resource_group.rodalies.name
  location                 = local.region
  account_tier             = "Standard"
  account_replication_type = "LRS" # copias en un solo centro de datos, lo más barato
}

resource "azurerm_storage_table" "retrasos" {
  name               = "retrasos"
  storage_account_id = azurerm_storage_account.almacen.id
}

resource "azurerm_container_app_environment" "entorno" {
  name                = "rodalies-entorno"
  resource_group_name = azurerm_resource_group.rodalies.name
  location            = local.region

  # Plan Consumption: solo se paga el rato que las cajas están encendidas
  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

resource "azurerm_container_app" "web" {
  name                         = "rodalies-web"
  resource_group_name          = azurerm_resource_group.rodalies.name
  container_app_environment_id = azurerm_container_app_environment.entorno.id
  workload_profile_name        = "Consumption"
  revision_mode                = "Single" # solo una versión encendida a la vez

  secret {
    name  = "conexion-tabla"
    value = local.conexion
  }

  template {
    min_replicas = 0 # sin visitas se apaga y no gasta
    max_replicas = 1 # aunque entre mucha gente, nunca más de una

    container {
      name   = "web"
      image  = "ghcr.io/pau210077/rodalies-web:1.0"
      cpu    = 0.25
      memory = "0.5Gi"

      # El programa busca CONEXION_TABLA y Azure se la da desde el secreto
      env {
        name        = "CONEXION_TABLA"
        secret_name = "conexion-tabla"
      }
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8000

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  # La versión de la caja la cambia GitHub Actions. Terraform no la toca
  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }
}

# El recolector: se enciende, hace una lectura y se apaga
resource "azurerm_container_app_job" "recolector" {
  name                         = "rodalies-recolector"
  resource_group_name          = azurerm_resource_group.rodalies.name
  location                     = local.region
  container_app_environment_id = azurerm_container_app_environment.entorno.id
  workload_profile_name        = "Consumption"

  replica_timeout_in_seconds = 240 # si se atasca, lo corta a los 4 minutos
  replica_retry_limit        = 0   # si falla no insiste, a los 5 minutos hay otra

  schedule_trigger_config {
    cron_expression = "*/5 * * * *"
  }

  secret {
    name  = "conexion-tabla"
    value = local.conexion
  }

  secret {
    name  = "canal-ntfy"
    value = var.canal_ntfy
  }

  template {
    container {
      name   = "recolector"
      image  = "ghcr.io/pau210077/rodalies-recolector:1.0"
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name        = "CONEXION_TABLA"
        secret_name = "conexion-tabla"
      }

      env {
        name        = "CANAL_NTFY"
        secret_name = "canal-ntfy"
      }
      env {
        name  = "LIMITE_MINUTOS"
        value = var.limite_minutos
      }
      env {
        name  = "LECTURAS_SEGUIDAS"
        value = var.lecturas_seguidas
      }
    }
  }

  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }
}

output "direccion_web" {
  value = "https://${azurerm_container_app.web.ingress[0].fqdn}"
}
