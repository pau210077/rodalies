# Montarlo en Azure

Necesitas una cuenta de Azure, Terraform y Azure CLI (la orden `az`). Los comandos son para PowerShell.

## Crear todo con Terraform

1. En `infra/main.tf`, cambia el nombre del almacén (`rodaliestfpau210077`). Tiene que ser único en todo Azure y ese ya es el mío.
2. Copia `infra/terraform.tfvars.example` como `infra/terraform.tfvars` y pon ahí tu canal de ntfy. Ese archivo no se sube a GitHub.
3. Entra en Azure y mira qué va a crear antes de crearlo:

```powershell
az login
cd infra
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
terraform init
terraform plan
```

Tiene que decir `6 to add, 0 to change, 0 to destroy`. Si es así:

```powershell
terraform apply
```

Al acabar enseña la dirección de la web. Los primeros datos salen en unos 5 minutos.

Terraform apunta lo que ha creado en `terraform.tfstate`. Dentro va la clave del almacén, así que no se comparte. Tampoco se borra: sin él, Terraform no sabe qué es suyo.

## Que GitHub publique solo

Terraform arranca con la versión 1.0 de las cajas. Las siguientes las pone el robot de `.github/workflows/publicar.yml`, que entra en Azure con OIDC: GitHub demuestra quién es y Azure le da un permiso que caduca.

Para eso creé una identidad con el papel Contributor solo sobre el grupo `rodalies-terraform`, que únicamente acepta la rama `main` de este repositorio. Sus tres identificadores están en los secretos de GitHub: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` y `AZURE_SUBSCRIPTION_ID`.

Si copias el proyecto, cambia también `pau210077` por tu usuario en `publicar.yml` y en `main.tf`.

## Borrarlo todo

```powershell
terraform destroy
```
