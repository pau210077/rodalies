# Comprueba que el recolector entiende las líneas y resta bien las horas
import os
from datetime import datetime

# El recolector pide esta variable al arrancar. Aquí vale cualquier cosa
os.environ.setdefault("CONEXION_TABLA", "de-mentira")

from recolector import MADRID, calcular_retraso, sacar_linea


def llegada(texto):
    # Renfe da las horas en segundos. Aquí las escribo normal y las convierto
    return str(int(datetime.fromisoformat(texto).replace(tzinfo=MADRID).timestamp()))


def test_la_r17_no_es_la_r1():
    assert sacar_linea("5156X25738R1") == "R1"
    assert sacar_linea("5156X15065R17") == "R17"


def test_r2_norte_y_r2_sur_cuentan_como_r2():
    assert sacar_linea("5156X25738R2N") == "R2"
    assert sacar_linea("5156X25738R2S") == "R2"


def test_tren_que_llega_cinco_minutos_tarde():
    assert calcular_retraso(llegada("2026-12-23 12:30"), "12:25:00") == 6


def test_tren_que_llega_antes_de_hora():
    assert calcular_retraso(llegada("2026-12-23 12:23"), "12:25:00") == -2


def test_tren_que_pasa_de_medianoche():
    # Tenía que llegar a las 23:58 y llega a las 00:04 del día siguiente
    assert calcular_retraso(llegada("2026-12-24 00:04"), "23:58:00") == 6
    # Renfe a veces escribe las 00:10 como 24:10
    assert calcular_retraso(llegada("2026-12-24 00:12"), "24:10:00") == 2
