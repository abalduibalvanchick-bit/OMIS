FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir 'psycopg[binary]>=3.2,<4' 'pika>=1.3,<2'
COPY omis_stage6/storage.py omis_stage6/gateway_worker.py ./
CMD ["python", "gateway_worker.py"]
