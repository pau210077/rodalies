# El botón rojo: borra una copia de la web al azar para ver cómo nace otra
import random
import urllib.request

from flask import Flask, jsonify, render_template
from kubernetes import client, config

ESPACIO = "default"
SOLO_LA_WEB = "app=web"  # la etiqueta de las copias de la web

app = Flask(__name__)
config.load_incluster_config()  # usa el carné que Kubernetes da a este panel
kubernetes = client.CoreV1Api()


def estado(pod):
    if pod.metadata.deletion_timestamp:
        return "apagándose"
    for condicion in pod.status.conditions or []:
        if condicion.type == "Ready" and condicion.status == "True":
            return "viva"
    return "arrancando"


def leer_copias():
    pods = kubernetes.list_namespaced_pod(ESPACIO, label_selector=SOLO_LA_WEB).items
    pods.sort(key=lambda pod: pod.metadata.creation_timestamp)
    return [{"nombre": pod.metadata.name, "estado": estado(pod)} for pod in pods]


def web_abierta():
    # Entro en la web como una visita más, a ver si contesta
    try:
        with urllib.request.urlopen("http://web/salud", timeout=2) as respuesta:
            return respuesta.status == 200
    except OSError:
        return False


@app.route("/")
def portada():
    return render_template("panel.html")


@app.route("/copias")
def copias():
    # La página pregunta aquí cada segundo
    return jsonify(copias=leer_copias(), web_abierta=web_abierta())


@app.route("/romper", methods=["POST"])
def romper():
    vivas = [copia["nombre"] for copia in leer_copias() if copia["estado"] == "viva"]
    if not vivas:
        return jsonify(borrada=None)
    elegida = random.choice(vivas)
    kubernetes.delete_namespaced_pod(elegida, ESPACIO)
    return jsonify(borrada=elegida)


@app.route("/salud")
def salud():
    return "OK"
