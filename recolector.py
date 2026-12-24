import gzip
import io
import json
import os
import re
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables import TableServiceClient
from azure.storage.blob import BlobServiceClient

import avisos

URL = "https://gtfsrt.renfe.com/trip_updates.json"
URL_HORARIO = "https://ssl.renfe.com/ftransit/Fichero_CER_FOMENTO/fomento_transit.zip"
LINEAS = ["R1", "R2", "R4"]
MADRID = ZoneInfo("Europe/Madrid")
DIA = 24 * 60 * 60  # segundos que tiene un día
HORAS_HORARIO = 6  # cada cuántas horas vuelvo a bajar el horario

# La dirección y la clave del almacén llegan de fuera, nunca escritas aquí
CONEXION = os.environ["CONEXION_TABLA"]


def sacar_linea(viaje):
    # La línea va al final: 5156X25738R1 es de la R1
    final = re.search(r"R\d+[NS]?$", viaje)
    if not final:
        return None
    return final.group().rstrip("NS")  # R2N y R2S cuentan como R2


def calcular_retraso(llegada, prevista):
    # Paso las dos horas a segundos desde medianoche y las resto
    real = datetime.fromtimestamp(int(llegada), MADRID)
    segundos_real = real.hour * 3600 + real.minute * 60 + real.second
    h, m, s = prevista.split(":")
    segundos_prevista = int(h) * 3600 + int(m) * 60 + int(s)
    # Esto arregla los trenes que pasan de medianoche
    diferencia = (segundos_real - segundos_prevista + DIA // 2) % DIA - DIA // 2
    return round(diferencia / 60)


def leer_trenes():
    # A qué hora LLEGARÁ cada tren a su próxima parada
    with urllib.request.urlopen(URL, timeout=30) as respuesta:
        datos = json.load(respuesta)
    trenes = {}
    for tren in datos["entity"]:
        aviso = tren.get("tripUpdate", {})
        viaje = aviso.get("trip", {}).get("tripId", "")
        paradas = aviso.get("stopTimeUpdate", [])
        if sacar_linea(viaje) in LINEAS and paradas:
            hora = paradas[0].get("arrival", {}).get("time")
            if hora:
                trenes[(viaje, paradas[0]["stopId"])] = hora
    return trenes


def bajar_horario():
    # El horario entero ocupa 272 MB. Me quedo solo con mis tres líneas
    print("Bajando el horario de Renfe...")
    with urllib.request.urlopen(URL_HORARIO, timeout=120) as respuesta:
        zip_renfe = zipfile.ZipFile(io.BytesIO(respuesta.read()))
    filas = []
    with zip_renfe.open("stop_times.txt") as archivo:
        for fila in io.TextIOWrapper(archivo, encoding="utf-8-sig"):
            columnas = [c.strip() for c in fila.split(",")]
            if len(columnas) >= 4 and sacar_linea(columnas[0]) in LINEAS:
                # viaje, estación, hora de llegada
                filas.append(f"{columnas[0]},{columnas[3]},{columnas[1]}")
    return "\n".join(filas)


def leer_horario():
    # Guardo el horario recortado en el almacén para no bajarlo cada 5 minutos
    almacen = BlobServiceClient.from_connection_string(CONEXION)
    carpeta = almacen.get_container_client("horario")
    if not carpeta.exists():
        carpeta.create_container()
    copia = carpeta.get_blob_client("horario.csv.gz")
    try:
        edad = datetime.now(timezone.utc) - copia.get_blob_properties().last_modified
        if edad < timedelta(hours=HORAS_HORARIO):
            return gzip.decompress(copia.download_blob().readall()).decode()
    except ResourceNotFoundError:
        pass  # la primera vez todavía no hay copia
    texto = bajar_horario()
    copia.upload_blob(gzip.compress(texto.encode()), overwrite=True)
    return texto


def guardar(retrasos):
    # Una fila por línea, con la hora de esta lectura
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
    almacen = TableServiceClient.from_connection_string(CONEXION)
    tabla = almacen.create_table_if_not_exists("retrasos")
    for linea in LINEAS:
        minutos = retrasos[linea]
        media = sum(minutos) / len(minutos) if minutos else 0
        datos = {
            "hora": ahora,
            "trenes": len(minutos),
            "media": round(media, 1),
            "maximo": max(minutos, default=0),
        }
        # Esta fila se queda para el historial
        tabla.upsert_entity({"PartitionKey": linea, "RowKey": ahora, **datos})
        # Esta se pisa cada vez: siempre es el último dato
        tabla.upsert_entity({"PartitionKey": "ultimo", "RowKey": linea, **datos})
        print(f"{linea}: {len(minutos)} trenes, retraso medio {media:.1f} min")
    # Con todo guardado, miro si toca avisar al móvil. Solo de la R1
    r1 = retrasos["R1"]
    media_r1 = sum(r1) / len(r1) if r1 else 0
    avisos.revisar(tabla, len(r1), media_r1, datetime.now(MADRID))


def main():
    print("Hora:", datetime.now(MADRID).strftime("%H:%M"))
    trenes = leer_trenes()

    # Busco a qué hora DEBÍA llegar cada tren
    previstas = {}
    for fila in leer_horario().splitlines():
        viaje, estacion, hora = fila.split(",")
        if (viaje, estacion) in trenes:
            previstas[(viaje, estacion)] = hora
    print(f"Cruzan con el horario: {len(previstas)} de {len(trenes)}")
    if len(previstas) < len(trenes) / 2:
        # Mejor no guardar nada que guardar algo falso
        raise SystemExit("Cruzan menos de la mitad, no guardo esta lectura")

    # Resto las dos horas, y eso es el retraso
    retrasos = {linea: [] for linea in LINEAS}
    for (viaje, estacion), hora in previstas.items():
        minutos = calcular_retraso(trenes[(viaje, estacion)], hora)
        retrasos[sacar_linea(viaje)].append(minutos)
    guardar(retrasos)


if __name__ == "__main__":
    main()
