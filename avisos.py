# Decide si toca avisar al móvil de los retrasos de la R1, y manda el aviso
import os
import urllib.request

from azure.core.exceptions import ResourceNotFoundError

NTFY = "https://ntfy.sh/"


def numero(nombre, normal):
    # Los límites llegan de fuera. Si no llega ninguno, uso el normal
    return int(os.environ.get(nombre, normal))


def leer_estado(tabla):
    # Lo que recuerdo de la lectura anterior, porque la caja se apaga cada vez
    try:
        return tabla.get_entity("avisos", "R1")
    except ResourceNotFoundError:
        # La primera vez todavía no hay nada apuntado
        return {
            "PartitionKey": "avisos",
            "RowKey": "R1",
            "seguidas": 0,  # lecturas seguidas con mucho retraso
            "avisado": False,  # si ya he avisado de esta incidencia
            "dia": "",
            "avisos_hoy": 0,
        }


def toca_avisar(estado, trenes, media, ahora):
    # Apunta la lectura nueva en el estado y responde sí o no
    hoy = ahora.strftime("%Y-%m-%d")
    if estado["dia"] != hoy:
        estado["dia"] = hoy
        estado["avisos_hoy"] = 0

    if trenes == 0:
        estado["seguidas"] = 0  # sin trenes no sé si va bien o mal
        return False
    if media <= numero("LIMITE_MINUTOS", 15):
        estado["seguidas"] = 0
        estado["avisado"] = False  # se ha recuperado
        return False

    estado["seguidas"] += 1
    return (
        estado["seguidas"] >= numero("LECTURAS_SEGUIDAS", 3)
        and not estado["avisado"]
        and estado["avisos_hoy"] < numero("MAXIMO_AVISOS_DIA", 2)
        and numero("AVISAR_DESDE_HORA", 7) <= ahora.hour < numero("AVISAR_HASTA_HORA", 22)
    )


def enviar(canal, texto):
    peticion = urllib.request.Request(
        NTFY + canal, data=texto.encode(), headers={"Title": "Rodalies R1"}
    )
    urllib.request.urlopen(peticion, timeout=10).close()


def revisar(tabla, trenes, media, ahora):
    canal = os.environ.get("CANAL_NTFY")
    if not canal:
        return  # en mi PC no hay canal, así que no aviso
    try:
        estado = leer_estado(tabla)
        if toca_avisar(estado, trenes, media, ahora):
            enviar(canal, f"La R1 lleva {media:.0f} min de retraso medio.")
            print("Aviso enviado")
            estado["avisado"] = True
            estado["avisos_hoy"] += 1
            hora = ahora.strftime("%Y-%m-%dT%H:%M")
            tabla.upsert_entity(
                {"PartitionKey": "avisos-enviados", "RowKey": hora, "media": media}
            )
        tabla.upsert_entity(estado)
    except Exception as error:
        # Solo digo el tipo de error: el texto entero podría llevar el canal.
        # Los retrasos ya están guardados, así que aquí no se pierde nada
        print("No he podido enviar el aviso:", type(error).__name__)
