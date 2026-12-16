FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY proto/servicio.proto proto/
RUN python -m grpc_tools.protoc -Iproto --python_out=. --grpc_python_out=. proto/servicio.proto
COPY *.py ./
COPY testing/test_dominio.py ./
