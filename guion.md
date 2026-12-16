# Guía de presentación · Pagos electrónicos

**Pregunta central** — ¿Qué sigue funcionando cuando cae un nodo y por qué?

La demostración dura ocho minutos. Después hay tres minutos de preguntas.

## Accesos rápidos para la presentación

[Preparar Docker](#antes-de-presentar) · [Diagrama PNG](../arquitectura.png) · [Registro del ensayo](docker-20261215-220420.log) · [Preguntas frecuentes](#preguntas-que-conviene-ensayar)

Después de levantar el proyecto, abran estos enlaces en el equipo que ejecuta Docker. Usen **8080 para la presentación**. El puerto **18080** corresponde al ensayo automatizado y tiene otros saldos.

| Si piden ver… | Qué abrir o mostrar |
|---|---|
| La página de la API | [Swagger UI](http://127.0.0.1:8080/docs). Desplieguen `GET /cuentas/{cuenta}`, pulsen **Try it out**, escriban `ana` y pulsen **Execute**. Muestren el código 200, el saldo y la réplica. |
| Qué réplica responde | [Salud de la API](http://127.0.0.1:8080/salud). Actualicen varias veces y miren `replica`. Esta ruta solo comprueba la API. |
| El servidor de pagos | Abran los saldos de [Ana](http://127.0.0.1:8080/cuentas/ana), [Beto](http://127.0.0.1:8080/cuentas/beto) y [Caja](http://127.0.0.1:8080/cuentas/caja). Cada consulta pasa por gRPC. |
| El resultado de una transferencia | En [Swagger UI](http://127.0.0.1:8080/docs), abran `GET /transferencias/{id_solicitud}` y peguen el ID devuelto por el POST. En PowerShell, `$id` muestra el primer ID y `$id2` el de la prueba del worker. |
| El worker | No tiene página web. En Docker Desktop, abran **Containers → pagos-ev5 → worker → Logs**. También pueden usar el comando de abajo en una segunda terminal. |
| La cola de RabbitMQ | El panel web es interno. Usen el comando de la cola para mostrar consumidores, mensajes en espera y mensajes entregados sin confirmar. |

**Si Swagger no carga**, usen los enlaces directos de saldo y los comandos del guion. La interfaz de Swagger descarga recursos de Internet. Las consultas locales funcionan sin esos recursos una vez iniciado el proyecto.

### Qué mostrar en la terminal

Abran otra ventana de PowerShell en `evaluacion`. Para seguir una transferencia en vivo, ejecuten este comando antes del POST. Busquen el mismo ID en `recibido`, `guardada` y `ACK`. Con **Ctrl+C** dejan de seguir los registros sin detener los servicios.

```powershell
docker compose logs -f --tail 12 worker servidor
```

Para comprobar la cola, ejecuten este comando con RabbitMQ encendido, primero con el worker activo y después con el worker detenido y una transferencia nueva.

```powershell
docker compose exec -T rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
```

En la fila `operaciones`, `consumers` indica cuántos consumidores están conectados, `messages_ready` cuántos mensajes esperan y `messages_unacknowledged` cuántos ya se entregaron pero siguen sin ACK. Si la cola estaba vacía y publican con el worker apagado, esperen **0, 1, 0**.

### ¿Qué pasa si se cae un nodo?

**Antes de la caída**, digan la predicción. **Después**, muestren la evidencia y recuperen el servicio con `docker compose start` seguido del nombre del nodo, por ejemplo `docker compose start worker`.

| Nodo | Qué responder | Cómo demostrarlo |
|---|---|---|
| `servidor` (gRPC) | La API sigue viva, pero no puede leer saldos, registrar pagos ni consultar resultados. El worker reencola las tareas si falla la conexión. | Comparen [salud](http://127.0.0.1:8080/salud) con [saldo](http://127.0.0.1:8080/cuentas/ana). La primera responde 200 y la segunda 503 o 504. Al volver, comprueben que se conservó el saldo. |
| `rabbitmq` | Los saldos y resultados guardados siguen disponibles. La API devuelve 503 si no puede confirmar una publicación nueva. | Consulten un saldo y hagan un POST con ID nuevo. Al recuperar el broker, consulten ese ID y, si sigue pendiente, repitan el POST con el **mismo ID y monto**. |
| `worker` | La API acepta el pago con 202, pero nadie procesa la tarea. El saldo sigue igual hasta que vuelva el consumidor. | Muestren `pendiente` y el mensaje en la cola. Reinicien el worker y consulten el mismo ID. Si cayó después del débito y antes del ACK, el servidor reconoce el ID y evita cobrar dos veces. |
| `api1` o `api2` | Nginx dirige las consultas a la otra réplica. La primera puede tardar más. | Actualicen [salud](http://127.0.0.1:8080/salud) y muestren que solo responde la réplica disponible. |
| `nginx` | Se pierde la única entrada HTTP, aunque los servicios internos sigan activos. | Abran [salud](http://127.0.0.1:8080/salud) y comparen con `docker compose ps -a`. |
| `cliente` | Deja de funcionar el cliente de terminal del contenedor. El navegador todavía puede llegar a Nginx. | Abran el [saldo de Ana](http://127.0.0.1:8080/cuentas/ana) desde el equipo. |

## Antes de presentar

1. Abran Docker Desktop y esperen a que el motor esté activo. Usen contenedores Linux.
2. En el Explorador de archivos, abran la carpeta `evaluacion` donde está `docker-compose.yml`. Escriban `powershell` en la barra de direcciones y presionen Enter. La terminal se abrirá en esa carpeta.
3. Ejecuten estos comandos antes de que empiece el tiempo. La primera construcción descarga las imágenes y los paquetes.

```powershell
docker compose up -d --build --wait
docker compose ps
docker compose exec -T cliente python cliente_http.py --repetir 4 GET /salud
```

Deben aparecer siete servicios en ejecución y respuestas de `api1` y `api2`. Si solo aparece una, esperen unos segundos y repitan la última línea. Dejen abierto el [diagrama en draw.io](../arquitectura.drawio) o la [imagen PNG para proyectar](../arquitectura.png). Amplíen la letra de la terminal. Mantengan la misma ventana para conservar las variables.

**Durante la presentación** usen solo los bloques del guion. El programa `probar.py` es un ensayo automatizado aparte que interrumpe varios nodos.

## 0:00–1:00 · Presentar el diagrama de arquitectura

> Simulamos una billetera con las cuentas de Ana, Beto y Caja. El cliente solo conoce HTTP. Nginx reparte las solicitudes entre dos réplicas FastAPI que comparten un servidor de pagos. Para ver el saldo necesitamos una respuesta inmediata, así que usamos gRPC con un plazo de dos segundos. Una transferencia puede esperar en una cola. Entregamos un ID para consultar después cómo terminó.

Señalen el puerto 8080 del host, el puerto 80 de Nginx y los puertos internos 8000, 50051 y 5672. Muestren los volúmenes de saldos y mensajes. La red de Compose es `sd_net`.

## 1:00–3:00 · Consultar el saldo y realizar una transferencia

**1. Anoten los saldos actuales.** El campo `replica` cambia aunque la cuenta sea la misma.

```powershell
docker compose exec -T cliente python cliente_http.py --repetir 4 GET /cuentas/ana
docker compose exec -T cliente python cliente_http.py GET /cuentas/beto
```

**2. Transfieran $500 de Ana a Beto.** Generen un ID nuevo para esta operación y guárdenlo.

```powershell
$id = "pago-" + [guid]::NewGuid().ToString("N").Substring(0,8)
docker compose exec -T cliente python cliente_http.py POST /transferencias origen=ana destino=beto monto=500 "id_solicitud=$id"
docker compose exec -T cliente python cliente_http.py GET "/transferencias/$id"
```

**3. Lean las respuestas.** El 202 significa que RabbitMQ confirmó la publicación. El GET puede mostrar `pendiente` o ya `completada`. Si hace falta, repitan solo el GET. Con los saldos iniciales, Ana pasa de $100.000 a $99.500 y Beto de $20.000 a $20.500. En otro ensayo, comparen con el paso 1.

**4. Repitan el mismo POST sin regenerar el ID.** Cuando ya está completada, la API devuelve 200 con el resultado anterior. Comprueben el saldo y muestren el ACK del worker.

```powershell
docker compose exec -T cliente python cliente_http.py POST /transferencias origen=ana destino=beto monto=500 "id_solicitud=$id"
docker compose exec -T cliente python cliente_http.py GET /cuentas/ana
docker compose logs --tail 6 worker
```

Busquen `delivery_mode=2`, `guardada` y después `ACK`. Hay una pausa de tres segundos entre guardar y confirmar para poder observar esa ventana. Si aún falta el ACK, repitan la lectura del registro.

## 3:00–5:00 · Detener el worker y recuperar la transferencia pendiente

**Primero digan la predicción en voz alta.**

> Si apagamos el worker, podremos consultar el saldo y publicar otra transferencia. Quedará pendiente en RabbitMQ. Cuando vuelva el consumidor, se moverán los $500 una sola vez.

**1. Apaguen el worker y envíen una segunda operación con otro ID.**

```powershell
docker compose kill worker
$id2 = "pago-" + [guid]::NewGuid().ToString("N").Substring(0,8)
docker compose exec -T cliente python cliente_http.py POST /transferencias origen=ana destino=beto monto=500 "id_solicitud=$id2"
docker compose exec -T cliente python cliente_http.py GET "/transferencias/$id2"
docker compose exec -T cliente python cliente_http.py GET /cuentas/ana
docker compose exec -T rabbitmq rabbitmqctl list_queues name durable messages_ready messages_unacknowledged
```

**2. Muestren la prueba.** El estado es `pendiente`. El saldo sigue igual. Si la cola estaba vacía, la fila `operaciones  true  1  0` indica una cola durable con un mensaje listo y ninguno entregado sin confirmar.

**3. Recuperen el nodo.** Esperen unos segundos y consulten el mismo ID.

```powershell
docker compose start worker
Start-Sleep -Seconds 5
docker compose exec -T cliente python cliente_http.py GET "/transferencias/$id2"
docker compose exec -T cliente python cliente_http.py GET /cuentas/ana
docker compose exec -T cliente python cliente_http.py GET /cuentas/beto
docker compose logs --tail 6 worker
```

> La cola durable conserva su definición. El mensaje persistente y el volumen permiten recuperarlo tras reiniciar el broker. El ACK manual se envía después de guardar el resultado. Si el worker cae entre guardar y confirmar, puede haber reentrega. El ID guardado con los saldos impide otro débito.

## 5:00–7:00 · Probar la caída del nodo que elija el docente

Consulten la [tabla de caídas](#qué-pasa-si-se-cae-un-nodo) y elijan **una sola fila**. Digan qué esperan que funcione y qué esperan que falle. Reemplacen el valor de `$nodo` por el servicio indicado. Si eligen el worker, repitan la demostración anterior con un ID nuevo.

```powershell
$nodo = "api1"
docker compose kill $nodo
docker compose ps -a
```

Si detuvieron `cliente`, abran el [saldo de Ana](http://127.0.0.1:8080/cuentas/ana) en el navegador. Para los demás nodos, usen el cliente de terminal.

```powershell
docker compose exec -T cliente python cliente_http.py GET /salud
docker compose exec -T cliente python cliente_http.py --repetir 4 GET /cuentas/ana
```

Si eligieron el servidor, basta una consulta fallida de saldo. **Solo para la caída de RabbitMQ**, prueben también la publicación.

```powershell
$id3 = "pago-" + [guid]::NewGuid().ToString("N").Substring(0,8)
docker compose exec -T cliente python cliente_http.py POST /transferencias origen=ana destino=beto monto=500 "id_solicitud=$id3"
```

**Recuperen siempre el nodo elegido.** El broker puede demorar más en volver. Esperen a que figure saludable en `ps` si tiene comprobación de salud.

```powershell
docker compose start $nodo
docker compose ps
docker compose exec -T cliente python cliente_http.py --repetir 4 GET /cuentas/ana
```

Si probaron el broker, repitan la línea del POST con el mismo `$id3` y consulten `GET "/transferencias/$id3"`. Si una réplica tarda en reaparecer, repitan la consulta tras cinco segundos.

## 7:00–8:00 · Mostrar los resultados y explicar las mejoras

Muestren que los saldos y los IDs se conservan al reiniciar el servidor. Expliquen por qué el worker confirma el mensaje después de guardar el resultado. Para respaldarlo, usen el [registro del ensayo en Docker](docker-20261215-220420.log) y la siguiente medición.

| GET /cuentas/ana desde el host | Respuestas HTTP 200 | Mediana | p95 | Máximo |
|---|---:|---:|---:|---:|
| Ambas réplicas | 40 de 40 | 4,19 ms | 26,71 ms | 28,03 ms |
| Inmediatamente después de detener api1 | 40 de 40 | 5,01 ms | 27,98 ms | 1.005,99 ms |

Se hicieron 40 consultas consecutivas por escenario a través de Nginx. El p95 corresponde al valor 38 al ordenar los 40 tiempos. Las dos réplicas permitieron mantener disponibles las consultas al perder una. El pico cercano a un segundo es compatible con el tiempo de conexión configurado en Nginx. Esta prueba mide continuidad y tiempos de respuesta en un equipo local, sin carga concurrente.

## Preguntas que conviene ensayar

- **¿Por qué registrar antes de publicar?** Las dos réplicas pueden consultar el mismo ID y detectar un cambio de monto. Si falla la publicación, un registro pendiente por sí solo no prueba que el mensaje esté en la cola. Se reintenta con el mismo ID.
- **¿Se puede procesar dos veces?** Puede repetirse la entrega. La transacción en SQLite guarda el resultado y los saldos juntos. Un ID ya resuelto recupera su respuesta anterior. Usar otro ID identifica otra transferencia.
- **¿Qué pasa si falta saldo?** El resultado queda `rechazada` con `SALDO_INSUFICIENTE`. El worker confirma el mensaje porque ya existe una decisión definitiva. Si falla la conexión con gRPC, lo devuelve a la cola.
- **¿Qué sigue siendo un punto único de falla?** Nginx es la única entrada, gRPC concentra las cuentas y RabbitMQ recibe las tareas. Cada caída afecta rutas distintas. Los volúmenes ayudan a recuperar el estado en el mismo equipo.

## Ensayo técnico aparte

Con Python 3.10 o superior y Docker Desktop, desde `evaluacion`:

```powershell
python -B testing/probar.py
docker compose -p pagos-ev5-testing logs --tail 24 worker servidor
docker compose -p pagos-ev5-testing stop
```

El ensayo usa el puerto 18080, otros volúmenes y una pausa de seis segundos antes del ACK. Detiene el worker con el resultado ya guardado, reinicia el servidor y vuelve a iniciar el consumidor. En el [log del ensayo](docker-20261215-220420.log), busquen `ff4f026aa7` y comparen las líneas de `REENTREGADO`, `repetido` y `ACK`. El worker recibió la transferencia dos veces y Ana pagó $500 una sola vez. El ensayo también transfiere $100 con otro ID, por lo que los saldos finales reflejan un movimiento total de $600. Cada ejecución genera IDs nuevos.

Al terminar la presentación, usen `docker compose stop` desde `evaluacion`. Los saldos se conservan para la próxima vez.
