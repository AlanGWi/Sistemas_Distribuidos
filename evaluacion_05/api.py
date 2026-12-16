import os
import socket
import time
from contextlib import closing
from uuid import uuid4

import grpc
import pika
from fastapi import FastAPI, HTTPException, Path, Response
from pydantic import BaseModel, Field

import servicio_pb2 as pb
import servicio_pb2_grpc as pb_grpc
from cola import conectar, declarar_cola, nombre_cola, publicar

REPLICA = os.environ.get("REPLICA", socket.gethostname())
NOMBRE = r"^[a-z0-9_]{1,30}$"
CUENTA = Path(pattern=NOMBRE, description="nombre de la cuenta, sin espacios")
IDENTIFICADOR = r"^[A-Za-z0-9_-]{1,64}$"
COLA = nombre_cola("operaciones")
app = FastAPI(title="API de pagos", version="1.0")
stub = pb_grpc.PagosStub(grpc.insecure_channel("servidor:50051"))


class Transferencia(BaseModel):
    id_solicitud: str = Field(default_factory=lambda: uuid4().hex, pattern=IDENTIFICADOR)
    origen: str = Field(pattern=NOMBRE)
    destino: str = Field(pattern=NOMBRE)
    monto: int = Field(strict=True, gt=0, le=2**63 - 1)


def pedir(llamada, solicitud):
    try:
        return llamada(solicitud, timeout=2)
    except grpc.RpcError as e:
        codigo = {
            grpc.StatusCode.NOT_FOUND: 404,
            grpc.StatusCode.ALREADY_EXISTS: 409,
            grpc.StatusCode.INVALID_ARGUMENT: 400,
            grpc.StatusCode.DEADLINE_EXCEEDED: 504,
        }.get(e.code(), 503)
        error = e.details() if codigo < 500 else e.code().name
        raise HTTPException(codigo, {"error": error, "replica": REPLICA}) from e


def describir(estado):
    datos = {"id_solicitud": estado.id_solicitud, "estado": estado.estado, "replica": REPLICA}
    if estado.error:
        datos["error"] = estado.error
    if estado.HasField("resultado"):
        r = estado.resultado
        datos["origen"] = {"cuenta": r.origen, "saldo": r.saldo_origen}
        datos["destino"] = {"cuenta": r.destino, "saldo": r.saldo_destino}
    return datos


@app.get("/salud")
def salud():
    return {"estado": "ok", "replica": REPLICA}


@app.get("/cuentas/{cuenta}")
def ver_cuenta(cuenta: str = CUENTA):
    r = pedir(stub.Saldo, pb.SaldoSolicitud(cuenta=cuenta))
    return {"cuenta": r.cuenta, "saldo": r.saldo, "replica": REPLICA}


@app.post("/transferencias", status_code=202)
def transferir(t: Transferencia, response: Response):
    estado = pedir(stub.Registrar, pb.TransferirSolicitud(**t.model_dump()))
    response.headers["Location"] = f"/transferencias/{t.id_solicitud}"
    if estado.estado != "pendiente":
        response.status_code = 200
        return describir(estado)

    mensaje = {"id": t.id_solicitud, "op": "TRANSFERIR", "origen": REPLICA,
               "args": [t.origen, t.destino, str(t.monto)], "t": time.time()}
    try:
        with closing(conectar(intentos=1)) as conexion:
            canal = conexion.channel()
            declarar_cola(canal, COLA)
            canal.confirm_delivery()
            publicar(canal, COLA, mensaje, persistente=True)
    except (pika.exceptions.AMQPError, OSError) as e:
        raise HTTPException(503, {"error": "PUBLICACION_NO_CONFIRMADA", "id_solicitud": t.id_solicitud,
                                  "replica": REPLICA}) from e
    return describir(estado)


@app.get("/transferencias/{id_solicitud}")
def consultar(id_solicitud: str = Path(pattern=IDENTIFICADOR)):
    return describir(pedir(stub.Consultar, pb.ConsultaSolicitud(id_solicitud=id_solicitud)))
