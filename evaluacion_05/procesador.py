import os
import time

import grpc
import pika

import servicio_pb2 as pb
import servicio_pb2_grpc as pb_grpc
from cola import conectar, declarar_cola, leer, log, nombre_cola

COLA = nombre_cola("operaciones")
PREFETCH = 1
PAUSA_ANTES_ACK = float(os.environ.get("PAUSA_ANTES_ACK", "0"))
stub = pb_grpc.PagosStub(grpc.insecure_channel("servidor:50051"))


def procesar(mensaje):
    if mensaje["op"] != "TRANSFERIR":
        raise ValueError("operacion desconocida")
    origen, destino, monto = mensaje["args"]
    solicitud = pb.TransferirSolicitud(id_solicitud=mensaje["id"], origen=origen,
                                       destino=destino, monto=int(monto))
    stub.Transferir(solicitud, timeout=2)
    return "completada"


def al_recibir(ch, metodo, propiedades, cuerpo):
    try:
        mensaje = leer(cuerpo)
        ids = mensaje["id"]
        marca = " (REENTREGADO)" if metodo.redelivered else ""
        log(f"recibido id={ids} op={mensaje['op']}{marca} delivery_mode={propiedades.delivery_mode}")
        resultado = procesar(mensaje)
    except (KeyError, TypeError, ValueError, OverflowError) as e:
        log(f"mensaje invalido: {e}")
        ch.basic_nack(delivery_tag=metodo.delivery_tag, requeue=False)
        return
    except grpc.RpcError as e:
        if e.code() == grpc.StatusCode.FAILED_PRECONDITION:
            resultado = f"rechazada {e.details()}"
        elif e.code() in (grpc.StatusCode.ALREADY_EXISTS, grpc.StatusCode.INVALID_ARGUMENT,
                          grpc.StatusCode.NOT_FOUND):
            log(f"solicitud invalida id={ids} {e.code().name}")
            ch.basic_nack(delivery_tag=metodo.delivery_tag, requeue=False)
            return
        else:
            log(f"sin resultado id={ids} {e.code().name}, reintento")
            time.sleep(1)
            ch.basic_nack(delivery_tag=metodo.delivery_tag, requeue=True)
            return

    log(f"guardada id={ids} {resultado}, antes del ACK")
    if PAUSA_ANTES_ACK > 0:
        time.sleep(PAUSA_ANTES_ACK)
    ch.basic_ack(delivery_tag=metodo.delivery_tag)
    log(f"ACK id={ids}")


def main():
    while True:
        try:
            conexion = conectar()
            canal = conexion.channel()
            declarar_cola(canal, COLA)
            canal.basic_qos(prefetch_count=PREFETCH)
            canal.basic_consume(queue=COLA, on_message_callback=al_recibir, auto_ack=False)
            log(f"esperando en '{COLA}', prefetch={PREFETCH}, ack manual")
            canal.start_consuming()
        except (pika.exceptions.AMQPError, OSError) as e:
            log(f"reconectando a RabbitMQ: {type(e).__name__}")
            time.sleep(1)


if __name__ == "__main__":
    main()
