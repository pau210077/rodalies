FROM python:3.13-slim
WORKDIR /app
# Flask hace la página, gunicorn la sirve y kubernetes habla con el clúster
RUN pip install --no-cache-dir flask==3.1.3 gunicorn==27.0.1 kubernetes==37.0.3
COPY panel.py .
COPY templates/ templates/
EXPOSE 9000
CMD ["gunicorn", "--bind", "0.0.0.0:9000", "--threads", "4", "panel:app"]
