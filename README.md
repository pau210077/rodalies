# ¿Cómo va Rodalies?

Una web que te dice cuántos minutos de retraso llevan ahora mismo los trenes de la R1, la R2 y la R4.

La web está en internet gracias a Azure, la nube de Microsoft. También la tengo en mi PC con Kubernetes, un programa que vuelve a levantarla cuando algo se cae.

[Abrir la web](https://rodalies-web.happygrass-2d356b86.spaincentral.azurecontainerapps.io) (si hace rato que no entra nadie, tarda unos segundos en despertarse)

![La web con el retraso de la R1, la R2 y la R4](docs/img/web.png)

*La R1 lleva 3 minutos de retraso medio; la R2 y la R4, 4. Cada barra negra es una hora del último día.*

## Qué problema resuelve y por qué lo hice

Renfe publica a qué hora llegará cada tren, pero en esos datos no dice cuánto retraso lleva. Esta web hace la resta y te lo enseña de un vistazo.

La hice para aprender. Quería pasar por todo el camino: hacer un programa, ponerlo en internet, que se actualice solo y ver qué pasa cuando algo se rompe.

## Cómo funciona

Imagina un restaurante:

- El cocinero va cada 5 minutos a buscar los datos de Renfe, calcula los retrasos y los deja en la nevera. Es un programa que llamo recolector.
- La nevera guarda los resultados. Es un almacén de datos en Azure.
- El camarero te trae lo que hay en la nevera cuando entras. Es la web.
- El encargado quiere siempre tres camareros en la sala. Si uno se va, pone otro. Eso es lo que hace Kubernetes.

Si el cocinero falla un día, el camarero te sirve lo último que quedó en la nevera, con su hora.

## La parte de Azure

Azure me deja tener la web encendida aunque mi PC esté apagado. Ahí hay tres cosas: la web, el recolector y el almacén.

Primero lo monté a mano, haciendo clic en la página de Azure. Después lo volví a crear con Terraform y borré lo que había hecho a mano. Terraform funciona como los planos de una casa: escribo en un archivo lo que quiero y él lo construye. Si mañana lo borro todo, con ese archivo lo tengo otra vez.

Cuando subo un cambio a GitHub, un robot (GitHub Actions) prueba el código y, si todo va bien, actualiza la web. Si una prueba falla, no toca nada. Lo comprobé rompiendo una prueba a propósito. El robot entra en Azure como un empleado con una tarjeta temporal: no hay ninguna contraseña guardada que se pueda robar.

## La parte de Kubernetes

Quería ver con mis ojos qué pasa cuando una web se cae, así que hice un botón rojo que la rompe.

![Panel con tres copias de la web en verde y un botón rojo que dice Romper una copia](docs/img/boton-rojo.png)

*Tengo tres copias de la web en mi PC. Acabo de pulsar el botón, ha borrado una y Kubernetes ya ha puesto otra en su lugar.*

![Gráfica que baja de 3 a 2 y vuelve a 3](docs/img/grafica.png)

*Lo mismo visto en Grafana, el programa que dibuja las gráficas. Las copias bajan de 3 a 2 y vuelven a 3 en menos de medio minuto. La web siguió abierta todo el rato.*

También pasó sin querer: el PC se me apagó de golpe con todo encendido. Al volver, Kubernetes levantó solo las tres copias.

Esto está solo en mi PC. Para una web tan pequeña no hace falta Kubernetes en la nube, y habría que pagar sus máquinas.

## El recorrido completo

```mermaid
flowchart TD
    renfe["Datos de Renfe"]
    subgraph azure["Azure"]
        recolector["Recolector<br>cada 5 minutos"]
        almacen[("Almacén")]
        web["Web"]
    end
    movil["Aviso en mi móvil"]
    visita["Quien entra en la web"]
    github["GitHub Actions<br>prueba y publica"]

    renfe --> recolector
    recolector -->|guarda los retrasos| almacen
    recolector -->|si la R1 va muy mal| movil
    almacen --> web
    web --> visita
    github -->|versión nueva| azure
```

1. Cada 5 minutos, Azure enciende el recolector.
2. El recolector mira a qué hora llegará cada tren y busca en el horario oficial a qué hora tenía que llegar.
3. Resta las dos horas, saca la media de cada línea, la guarda y se apaga.
4. Cuando alguien entra, la web lee lo último que hay guardado y lo enseña.
5. Si la R1 pasa de 15 minutos de media en tres lecturas seguidas, me llega un aviso al móvil. Como mucho dos al día y ninguno de noche.

![Aviso en el móvil: la R1 lleva 8 min de retraso medio](docs/img/aviso.png)

*Un aviso de prueba, con el límite bajado para no tener que esperar a un retraso grande.*

## Qué he usado

| Herramienta | Para qué sirve | Por qué esta |
|---|---|---|
| Azure Container Apps | Tener la web y el recolector en internet | Se apaga cuando no se usa. Una máquina virtual estaría encendida todo el día |
| Terraform | Dejar escrito lo que hay en Azure | Lo puedo repetir o borrar con una orden, y a clics no |
| Kubernetes (k3d) | Mantener vivas tres copias de la web | Quería verlo por dentro, y en mi PC es gratis |
| Prometheus y Grafana | Ver en una gráfica cuántas copias hay | La caída se ve, en vez de leerla en una lista |
| Docker | Meter cada programa en una caja con todo lo que necesita | La misma caja vale para mi PC, Azure y Kubernetes |
| GitHub Actions | Probar y publicar cada cambio | El código ya está en GitHub y no guardo contraseñas de Azure |
| Python | Calcular los retrasos y hacer la web | Con pocos archivos basta |
| ntfy | Mandar el aviso al móvil | No pide cuenta |

## Cómo probarlo

Necesitas Git y Docker Desktop encendido. En PowerShell:

```powershell
git clone https://github.com/pau210077/rodalies.git
cd rodalies
$clave = [Convert]::ToBase64String([guid]::NewGuid().ToByteArray() + [guid]::NewGuid().ToByteArray())
"CLAVE_AZURITE=$clave" | Out-File .env -Encoding ascii
docker compose up --build
```

Las líneas de la clave inventan una contraseña para el almacén de pruebas y la guardan en `.env`, que no se sube a GitHub. En Linux o Mac se hace con `echo "CLAVE_AZURITE=$(openssl rand -base64 32)" > .env`.

Abre http://localhost:8000. La primera vez, los datos pueden tardar un par de minutos.

Para borrarlo todo, para el programa con Ctrl+C y ejecuta:

```powershell
docker compose down -v --rmi local
```

Las otras dos partes tienen su propia guía: [montarlo en Azure](docs/azure.md) y [montarlo en Kubernetes](docs/kubernetes.md).

## Lo que cuesta y cómo está protegido

Lo monté el 23 de diciembre de 2026 y todavía no tengo la factura de un mes entero. Para gastar poco:

- La web se apaga sin visitas y nunca hay más de una copia en Azure.
- El recolector se enciende, hace una lectura y se apaga.
- Azure [regala cada mes una parte del uso](https://azure.microsoft.com/es-es/pricing/details/container-apps/).
- Tengo una alerta por si paso de 5 €.

Sobre la seguridad:

- En el código no hay contraseñas. La clave del almacén y el canal de los avisos están guardados como secretos en Azure.
- El robot de GitHub solo tiene permiso sobre el grupo de este proyecto.
- El botón rojo solo puede ver y borrar copias, y solo se abre desde mi PC.

## Problemas que tuve

- La web estaba encendida, pero no se podía abrir. Azure solo dejaba entrar desde su propia red, y se notaba en la dirección, que llevaba `.internal.`. La abrí a internet y funcionó.
- Kubernetes no me contestaba. La orden `kubectl` lo buscaba en una dirección a la que mi PC no llegaba. La cambié por `127.0.0.1`, que es el propio PC.
- Salían trenes de otra línea. Al buscar «R1» también aparecía la R17. Ahora se compara el nombre exacto.
- El horario de Renfe ocupa 272 MB, demasiado para bajarlo cada 5 minutos. El recolector lo baja cada 6 horas y se queda solo con mis tres líneas.
- Docker no arrancaba. A Windows le faltaba el componente de máquinas virtuales. Lo instalé y reinicié.

## Lo que le falta

- Si el recolector se para, la web enseña el último dato con su hora, pero no avisa de que es viejo.
- La web puede leer y escribir en el almacén, y solo necesita leer. Le daría un permiso más pequeño.
- El archivo donde Terraform apunta lo que ha creado está solo en mi PC. Lo guardaría en Azure.
- Los datos antiguos no se borran nunca.

## Datos

Son de [Renfe Data](https://data.renfe.com), con licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es). Los retrasos los calcula este proyecto y no son oficiales.
