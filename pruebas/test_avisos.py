# Comprueba las reglas de los avisos sin mandar nada a mi móvil
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from azure.core.exceptions import ResourceNotFoundError

import avisos

MEDIODIA = datetime(2026, 12, 23, 12, 0)


class TablaDeMentira:
    # Hace de tabla de Azure, pero guarda las filas en memoria
    def __init__(self):
        self.filas = {}

    def upsert_entity(self, fila):
        self.filas[(fila["PartitionKey"], fila["RowKey"])] = dict(fila)

    def get_entity(self, grupo, nombre):
        if (grupo, nombre) not in self.filas:
            raise ResourceNotFoundError()
        return dict(self.filas[(grupo, nombre)])


@pytest.fixture
def tabla():
    return TablaDeMentira()


@pytest.fixture
def movil(monkeypatch):
    # Un ntfy de mentira en este mismo ordenador. Apunta lo que recibe
    class Ntfy(BaseHTTPRequestHandler):
        recibidos = []
        respuesta = 200

        def do_POST(self):
            texto = self.rfile.read(int(self.headers["Content-Length"])).decode()
            if Ntfy.respuesta == 200:
                Ntfy.recibidos.append((self.path, texto))
            self.send_response(Ntfy.respuesta)
            self.end_headers()

        def log_message(self, *_):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Ntfy)
    Thread(target=servidor.serve_forever, args=[0.01], daemon=True).start()
    monkeypatch.setattr(avisos, "NTFY", f"http://127.0.0.1:{servidor.server_port}/")
    monkeypatch.setenv("CANAL_NTFY", "canal-secreto")
    yield Ntfy
    servidor.shutdown()
    servidor.server_close()


def lecturas(tabla, *retrasos, cuando=MEDIODIA, trenes=10):
    # Hace como si llegaran varias lecturas de la R1, una detrás de otra
    for media in retrasos:
        avisos.revisar(tabla, trenes, media, cuando)


def test_avisa_a_la_tercera_lectura_seguida(tabla, movil):
    lecturas(tabla, 20, 20)
    assert movil.recibidos == []
    lecturas(tabla, 20)
    assert movil.recibidos == [("/canal-secreto", "La R1 lleva 20 min de retraso medio.")]


def test_quince_minutos_justos_no_es_pasarse(tabla, movil):
    lecturas(tabla, 15, 15, 15, 15)
    assert movil.recibidos == []


def test_si_una_lectura_va_bien_empieza_a_contar_de_nuevo(tabla, movil):
    lecturas(tabla, 20, 20, 5, 20, 20)
    assert movil.recibidos == []


def test_una_lectura_sin_trenes_corta_la_cuenta(tabla, movil):
    lecturas(tabla, 20, 20)
    lecturas(tabla, 0, trenes=0)
    lecturas(tabla, 20, 20)
    assert movil.recibidos == []


def test_no_repite_el_aviso_de_la_misma_incidencia(tabla, movil):
    lecturas(tabla, 20, 20, 20, 25, 30, 30, 30, 30)
    assert len(movil.recibidos) == 1


def test_quedarse_sin_trenes_no_cuenta_como_recuperarse(tabla, movil):
    lecturas(tabla, 20, 20, 20)
    lecturas(tabla, 0, trenes=0)
    lecturas(tabla, 20, 20, 20)
    assert len(movil.recibidos) == 1


def test_si_se_recupera_y_vuelve_a_fallar_avisa_otra_vez(tabla, movil):
    lecturas(tabla, 20, 20, 20, 5, 20, 20, 20)
    assert len(movil.recibidos) == 2


def test_maximo_dos_avisos_al_dia_y_manana_vuelve_a_poder(tabla, movil):
    incidencia = [20, 20, 20, 5]
    lecturas(tabla, *incidencia * 4)
    assert len(movil.recibidos) == 2
    lecturas(tabla, *incidencia, cuando=datetime(2026, 12, 24, 12, 0))
    assert len(movil.recibidos) == 3


@pytest.mark.parametrize("hora, minuto", [(22, 0), (23, 30), (3, 0), (6, 59)])
def test_de_noche_no_avisa(tabla, movil, hora, minuto):
    lecturas(tabla, 20, 20, 20, cuando=datetime(2026, 12, 23, hora, minuto))
    assert movil.recibidos == []


@pytest.mark.parametrize("hora, minuto", [(7, 0), (21, 59)])
def test_de_siete_a_diez_de_la_noche_si_avisa(tabla, movil, hora, minuto):
    lecturas(tabla, 20, 20, 20, cuando=datetime(2026, 12, 23, hora, minuto))
    assert len(movil.recibidos) == 1


def test_guarda_en_la_tabla_los_avisos_enviados(tabla, movil):
    lecturas(tabla, 20, 20, 20)
    enviados = [f for f in tabla.filas.values() if f["PartitionKey"] == "avisos-enviados"]
    assert enviados == [
        {"PartitionKey": "avisos-enviados", "RowKey": "2026-12-23T12:00", "media": 20}
    ]


def test_si_ntfy_falla_no_rompe_nada_y_lo_intenta_en_la_siguiente(tabla, movil):
    movil.respuesta = 500
    lecturas(tabla, 20, 20, 20)
    movil.respuesta = 200
    lecturas(tabla, 20)
    assert len(movil.recibidos) == 1


def test_el_canal_no_sale_en_los_registros(tabla, movil, monkeypatch, capsys):
    lecturas(tabla, 20, 20, 20, 5)
    movil.respuesta = 500
    lecturas(tabla, 20, 20, 20, 5)
    # Un canal mal escrito también da error, y ese error lleva el nombre dentro
    monkeypatch.setenv("CANAL_NTFY", "canal secreto")
    lecturas(tabla, 20, 20, 20)
    registros = capsys.readouterr()
    assert "No he podido enviar el aviso" in registros.out
    assert "secreto" not in registros.out + registros.err


def test_sin_canal_no_hace_nada(tabla, movil, monkeypatch):
    monkeypatch.delenv("CANAL_NTFY")
    lecturas(tabla, 20, 20, 20)
    assert movil.recibidos == [] and tabla.filas == {}


def test_los_limites_se_cambian_con_variables_de_entorno(tabla, movil, monkeypatch):
    monkeypatch.setenv("LIMITE_MINUTOS", "-99")
    monkeypatch.setenv("LECTURAS_SEGUIDAS", "1")
    lecturas(tabla, 0)
    assert len(movil.recibidos) == 1
