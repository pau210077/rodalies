# ¿Cómo va Rodalies?

Una web que dice cuántos minutos de retraso llevan la R1, la R2 y la R4 de Rodalies, con datos nuevos cada 5 minutos.

**[Abrir la web](https://rodalies-web.happygrass-2d356b86.spaincentral.azurecontainerapps.io)** (si hace rato que no entra nadie, la primera visita tarda unos segundos)

![A la izquierda, tres copias de la web y un botón rojo. A la derecha, una gráfica que baja de 3 a 2 y vuelve a 3](fotos/boton-rojo.png)

En esta foto estoy rompiendo la web a propósito. Tengo tres copias encendidas en mi PC y el botón rojo borra una. La gráfica baja de 3 a 2, Kubernetes crea otra copia y vuelve a 3 en menos de medio minuto. La web sigue abierta todo el rato.

Y así se ve la web:

<img src="fotos/web.png" width="500" alt="La web con el retraso medio de la R1 y la R2 y una barra por cada hora del último día">

## Cómo funciona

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

    renfe --> recolector
    recolector -->|guarda los retrasos| almacen
    recolector -->|si la R1 va muy mal| movil
    almacen --> web
    web --> visita
```

Renfe publica a qué hora llegará cada tren, pero no cuánto retraso lleva. El recolector busca en el horario oficial a qué hora tenía que llegar, resta las dos horas y guarda la media de cada línea. La web solo lee lo que hay guardado.

Si la R1 pasa de 15 minutos de retraso medio en tres lecturas seguidas, me llega un aviso al móvil. Como mucho son dos al día, y ninguno de noche. Este es de una prueba, con el límite bajado para no tener que esperar a un retraso grande:

<img src="fotos/aviso.png" width="400" alt="Aviso en el móvil: la R1 lleva 8 min de retraso medio">

## Qué he usado y para qué

| Herramienta | Para qué |
|---|---|
| Python | Calcular los retrasos y hacer la web |
| Docker | Meter cada programa en una caja que funciona igual en mi PC y en Azure |
| Azure Container Apps | Tener la web en internet aunque mi PC esté apagado |
| Terraform | Dejar escrito en un archivo todo lo que hay en Azure, para poder repetirlo o borrarlo con una orden |
| GitHub Actions | Pasar las pruebas y publicar la web cada vez que subo un cambio |
| ntfy | Mandar los avisos al móvil |
| Kubernetes (k3d) | Mantener siempre tres copias de la web, en mi PC |
| Prometheus y Grafana | Ver en una gráfica cuántas copias hay vivas |

Si falla una prueba, no se publica nada y la web se queda como estaba. Lo comprobé subiendo una prueba rota a propósito.

En el código no hay contraseñas. La clave del almacén y el canal de los avisos están guardados como secretos en Azure, y GitHub entra en Azure con un permiso temporal (OIDC).

## Lo que cuesta

Lo monté el 23 de diciembre de 2026, así que todavía no tengo la factura de un mes entero. Está pensado para gastar poco:

- La web se apaga cuando no entra nadie y nunca hay más de una copia en Azure.
- El recolector se enciende, hace una lectura y se apaga.
- Azure [regala cada mes una parte del uso](https://azure.microsoft.com/es-es/pricing/details/container-apps/).
- Tengo una alerta de 5 € por si algo se dispara.

Kubernetes solo lo uso en mi PC. Para una web tan pequeña basta con Container Apps, y en Azure tendría que pagar las máquinas del clúster.

## Problemas que resolví

- **Salían trenes de otra línea.** Al buscar «R1» también aparecía la R17. Ahora se compara el nombre exacto de la línea.
- **El horario de Renfe ocupa 272 MB.** Es demasiado para GitHub y para bajarlo cada 5 minutos. El recolector lo baja cada 6 horas y se queda solo con mis tres líneas.
- **La web estaba encendida, pero no se podía abrir.** La dirección llevaba `.internal.`, porque en Azure la entrada estaba limitada a su propia red. La abrí a internet y funcionó.
- **Docker no arrancaba.** A Windows le faltaba el componente de máquinas virtuales que usa WSL2. Lo instalé y reinicié.
- **Azure no me dejaba entrar desde la terminal.** Faltaba la verificación en dos pasos. Se arregla diciéndole en qué directorio entro: `az login --tenant`.
- **El PC se me apagó de golpe con todo encendido.** Al volver, Kubernetes levantó solo las tres copias. En la gráfica se ve el corte.

## Encenderlo en tu PC

Hace falta Docker Desktop. En PowerShell, dentro de la carpeta del proyecto:

```powershell
$clave = [Convert]::ToBase64String([guid]::NewGuid().ToByteArray() + [guid]::NewGuid().ToByteArray())
"CLAVE_AZURITE=$clave" | Out-File .env -Encoding ascii
docker compose up --build
```

Las dos primeras líneas inventan una clave para el almacén de pruebas y la guardan en `.env`, que no se sube a GitHub. La web se abre en http://localhost:8000 y los primeros datos tardan un par de minutos. En tu PC no se mandan avisos.

## Datos

Los datos son de [Renfe Data](https://data.renfe.com), con licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es). Los retrasos los calcula este proyecto y no son oficiales.
