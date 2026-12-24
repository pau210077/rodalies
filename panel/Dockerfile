# La base: un Linux pequeño que ya trae Python
FROM python:3.13-slim
# La carpeta de trabajo dentro de la caja
WORKDIR /app
# Flask hace la página, gunicorn la sirve y kubernetes habla con el clúster
RUN pip install --no-cache-dir flask==3.1.3 gunicorn==27.0.1 kubernetes==37.0.3
# Meto mi programa y la página en la caja
COPY panel.py .
COPY templates/ templates/
# El panel escucha en el puerto 9000
EXPOSE 9000
# Lo que hace la caja al encenderse: arrancar el panel
CMD ["gunicorn", "--bind", "0.0.0.0:9000", "--threads", "4", "panel:app"]
