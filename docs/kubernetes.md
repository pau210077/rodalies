# Montarlo en Kubernetes, en tu PC

Necesitas Docker Desktop encendido, `k3d`, `kubectl` y `helm`. Los comandos son para PowerShell, desde la carpeta del proyecto.

## 1. Crear el clúster

```powershell
k3d cluster create rodalies -p "8080:80@loadbalancer"
kubectl get nodes
```

Si `kubectl` no contesta, seguramente busca el clúster en `host.docker.internal`. A mí me pasó, y se arregla así:

```powershell
$puerto = (docker port k3d-rodalies-serverlb 6443 | Select-Object -First 1).Split(":")[-1]
kubectl config set-cluster k3d-rodalies --server="https://127.0.0.1:$puerto"
```

## 2. Meter las cajas

```powershell
docker build -t rodalies-web:1.0 -f Dockerfile.web .
docker build -t rodalies-recolector:1.0 -f Dockerfile.recolector .
docker build -t rodalies-panel:1.0 panel
k3d image import rodalies-web:1.0 rodalies-recolector:1.0 rodalies-panel:1.0 -c rodalies
```

## 3. Crear la clave del almacén

Inventa una clave y la guarda dentro del clúster. No queda en ningún archivo.

```powershell
$clave = [Convert]::ToBase64String([guid]::NewGuid().ToByteArray() + [guid]::NewGuid().ToByteArray())
kubectl create secret generic almacen "--from-literal=cuentas=rodalies:$clave" "--from-literal=conexion=DefaultEndpointsProtocol=http;AccountName=rodalies;AccountKey=$clave;BlobEndpoint=http://azurite:10000/rodalies;TableEndpoint=http://azurite:10002/rodalies;"
```

## 4. Encenderlo

```powershell
kubectl apply -f k8s/
kubectl get pods
```

La web está en http://localhost:8080. El recolector pasa cada 5 minutos, así que al principio sale sin datos.

## 5. La gráfica

```powershell
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitor prometheus-community/kube-prometheus-stack -n monitoring --create-namespace --set prometheus.prometheusSpec.scrapeInterval=5s --set grafana.persistence.enabled=true
```

Prometheus mira cada 5 segundos. Si mirara menos a menudo, una copia podría caer y volver sin que se viera.

La contraseña de Grafana (el usuario es `admin`):

```powershell
$p = kubectl get secret monitor-grafana -n monitoring -o jsonpath="{.data.admin-password}"
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($p))
```

Abre Grafana y el botón rojo, cada uno en su terminal:

```powershell
kubectl port-forward -n monitoring svc/monitor-grafana 3000:80
```

```powershell
kubectl port-forward svc/panel 9000:9000
```

En http://localhost:3000, crea una gráfica con esta consulta:

```
max(kube_deployment_status_replicas_available{deployment="web"})
```

## 6. Romperlo

Entra en http://localhost:9000 y pulsa el botón una vez. La gráfica baja a 2 y vuelve a 3. En `k8s/web.yaml` pone que quiero tres copias, y Kubernetes compara todo el rato lo que hay con lo que pone ahí.

Si lo pulsas tres veces seguidas te quedas sin copias, y la web se cae hasta que arranca una.

## Apagar y borrar

```powershell
k3d cluster stop rodalies
k3d cluster start rodalies
k3d cluster delete rodalies
```

`stop` lo apaga y conserva los datos, `start` lo vuelve a encender y `delete` lo borra todo.
