import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from azure.core.exceptions import AzureError, ResourceNotFoundError
from azure.data.tables import TableClient
from flask import Flask, render_template

LINEAS = ["R1", "R2", "R4"]
MADRID = ZoneInfo("Europe/Madrid")

app = Flask(__name__)
tabla = TableClient.from_connection_string(
    os.environ["CONEXION_TABLA"], "retrasos", retry_total=1
)


def hora_madrid(texto):
    # En la tabla las horas van en UTC. Aquí las paso a hora de Madrid
    return datetime.fromisoformat(texto).replace(tzinfo=timezone.utc).astimezone(MADRID)


def media(lecturas):
    # De madrugada no hay trenes: esas lecturas no cuentan
    minutos = [fila["media"] for fila in lecturas if fila["trenes"] > 0]
    return sum(minutos) / len(minutos) if minutos else None


def leer_linea(linea, ultimo, ahora):
    # Lecturas de las últimas 24 horas de una línea
    desde = (ahora - timedelta(hours=23)).replace(minute=0)
    desde_utc = desde.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M")
    lecturas = list(
        tabla.query_entities(f"PartitionKey eq '{linea}' and RowKey ge '{desde_utc}'")
    )
    # Las junto por horas, una barra por hora
    horas = []
    for i in range(24):
        hora = (desde.astimezone(timezone.utc) + timedelta(hours=i)).astimezone(MADRID)
        clave = hora.strftime("%d %H")
        de_esa_hora = [f for f in lecturas if hora_madrid(f["hora"]).strftime("%d %H") == clave]
        horas.append({"hora": hora.strftime("%H"), "media": media(de_esa_hora)})
    de_hoy = [f for f in lecturas if hora_madrid(f["hora"]).date() == ahora.date()]
    return {"nombre": linea, "ultimo": ultimo, "horas": horas, "media_hoy": media(de_hoy)}


@app.route("/")
def portada():
    try:
        ultimos = {f["RowKey"]: f for f in tabla.query_entities("PartitionKey eq 'ultimo'")}
    except ResourceNotFoundError:
        ultimos = {}  # el recolector todavía no ha creado la tabla
    except AzureError:
        return render_template("pagina.html", error=True), 503
    if not ultimos:
        return render_template("pagina.html")

    ahora = datetime.now(MADRID)
    lineas = [leer_linea(nombre, ultimos[nombre], ahora) for nombre in LINEAS if nombre in ultimos]
    con_datos = [linea for linea in lineas if linea["media_hoy"] is not None]
    peor = max(con_datos, key=lambda linea: linea["media_hoy"], default=None)
    actualizado = hora_madrid(max(f["hora"] for f in ultimos.values()))
    return render_template(
        "pagina.html",
        lineas=lineas,
        peor=peor,
        actualizado=actualizado,
        es_de_hoy=actualizado.date() == ahora.date(),
    )


@app.route("/salud")
def salud():
    # Azure y Kubernetes preguntan aquí si la web está viva
    return "OK"
