import signal
import sqlite3
import threading
from concurrent import futures
from contextlib import closing, contextmanager

import grpc

import dominio
import servicio_pb2 as pb
import servicio_pb2_grpc as pb_grpc


class Pagos(pb_grpc.PagosServicer):
    def __init__(self, ruta="/datos/pagos.sqlite"):
        self.ruta = ruta
        self.lock = threading.Lock()
        with self.transaccion() as db:
            db.execute("CREATE TABLE IF NOT EXISTS cuentas (cuenta TEXT PRIMARY KEY, saldo INTEGER)")
            db.execute("CREATE TABLE IF NOT EXISTS solicitudes (id TEXT PRIMARY KEY, datos BLOB, estado BLOB)")
            db.executemany("INSERT OR IGNORE INTO cuentas VALUES (?, ?)", dominio.cuentas.items())

    @contextmanager
    def transaccion(self):
        with self.lock, closing(sqlite3.connect(self.ruta)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def Saldo(self, request, context):
        with self.transaccion() as db:
            dominio.cuentas = dict(db.execute("SELECT cuenta, saldo FROM cuentas"))
            try:
                datos = dominio.saldo(request.cuenta)
            except dominio.ErrorParametros as e:
                context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(e))
            except dominio.ErrorDominio as e:
                context.abort(grpc.StatusCode.NOT_FOUND, str(e))
        return pb.SaldoRespuesta(**datos)

    def buscar(self, db, request, context):
        fila = db.execute("SELECT datos, estado FROM solicitudes WHERE id = ?",
                          (request.id_solicitud,)).fetchone()
        if fila is None:
            return None
        if isinstance(request, pb.TransferirSolicitud) and request != pb.TransferirSolicitud.FromString(fila[0]):
            context.abort(grpc.StatusCode.ALREADY_EXISTS, "ID_CON_OTROS_DATOS")
        return pb.EstadoTransferencia.FromString(fila[1])

    def Registrar(self, request, context):
        if not request.id_solicitud or request.monto <= 0:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "SOLICITUD_INVALIDA")
        with self.transaccion() as db:
            estado = self.buscar(db, request, context)
            if estado is None:
                estado = pb.EstadoTransferencia(id_solicitud=request.id_solicitud, estado="pendiente")
                db.execute("INSERT INTO solicitudes VALUES (?, ?, ?)",
                           (request.id_solicitud, request.SerializeToString(), estado.SerializeToString()))
            return estado

    def Consultar(self, request, context):
        with self.transaccion() as db:
            estado = self.buscar(db, request, context)
            if estado is None:
                context.abort(grpc.StatusCode.NOT_FOUND, "SOLICITUD_NO_EXISTE")
            return estado

    def Transferir(self, request, context):
        ids = request.id_solicitud
        with self.transaccion() as db:
            estado = self.buscar(db, request, context)
            if estado is None:
                context.abort(grpc.StatusCode.NOT_FOUND, "SOLICITUD_NO_EXISTE")
            if estado.estado == "pendiente":
                dominio.cuentas = dict(db.execute("SELECT cuenta, saldo FROM cuentas"))
                try:
                    datos = dominio.transferir(request.origen, request.destino, request.monto)
                except (dominio.ErrorDominio, dominio.ErrorParametros) as e:
                    estado.estado = "rechazada"
                    estado.error = str(e)
                else:
                    estado.estado = "completada"
                    estado.resultado.CopyFrom(pb.TransferirRespuesta(**datos))
                    db.executemany("UPDATE cuentas SET saldo = ? WHERE cuenta = ?",
                                   [(saldo, cuenta) for cuenta, saldo in dominio.cuentas.items()])
                db.execute("UPDATE solicitudes SET estado = ? WHERE id = ?", (estado.SerializeToString(), ids))
            else:
                print(f"Transferir id={ids} repetido, devuelvo lo guardado SIN aplicar de nuevo")

        print(f"Transferir id={ids} estado={estado.estado}")
        if estado.error:
            context.abort(grpc.StatusCode.FAILED_PRECONDITION, estado.error)
        return estado.resultado


def main():
    servidor = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    pb_grpc.add_PagosServicer_to_server(Pagos(), servidor)
    servidor.add_insecure_port("0.0.0.0:50051")
    servidor.start()
    print("gRPC escuchando en 50051")
    signal.signal(signal.SIGTERM, lambda *_: servidor.stop(1))
    servidor.wait_for_termination()


if __name__ == "__main__":
    main()
