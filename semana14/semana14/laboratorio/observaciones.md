# Semana 14, observaciones del laboratorio (Guía N°6)

Equipo pagos  Dominio pagos  Fecha 27-11-2026

Integrantes Alan Gimilio y Diego Leiva

## Paso 2. Filtrado por tópico con el dominio propio

Claves de ruteo de nuestro dominio, con la forma `<dominio>.<operacion>.<objeto>`

| Suscriptor | Claves de enlace (CLAVES) | Cola (temporal o durable) |
|---|---|---|
| `auditoria` | `#` | Durable, con nombre |
| `transferencias` | `pagos.transferir.*` | Temporal |
| `cuentas` | `pagos.*.cuenta` | Temporal |

Antes de publicar, anoten qué suscriptor creen que recibe cada evento (sí o no). Después anoten lo que vieron.

| Clave publicada | auditoria (predicción / visto) | Transferencias (predicción / visto) | Cuentas (predicción / visto) |
|---|---|---|---|
| `pagos.transferir.cuenta` | Sí / Sí | Sí / Sí | Sí / Sí |
| `pagos.saldo.cuenta` | Sí / Sí | No / No | Sí / Sí |
| `pagos.transferir.transaccion` | Sí / Sí | Sí / Sí | No / No |
| `pagos.listar.cuentas` | Sí / Sí | No / No | No / No |

Evento publicado cuando nadie estaba suscrito. ¿Qué mostró `evento.py` y por qué?

> `evento.py` mostró que se descartó un evento porque ninguna cola tenía una clave de enlace que coincidiera con `pagos.transferir.cuenta`.

## Paso 3. Falla provocada, suscriptores apagados

Publicamos 3 eventos con los dos suscriptores detenidos.

| Suscriptor | Tipo de cola | Eventos recibidos al volver |
|---|---|---|
| auditoria | durable | 3 de 3 |
| transferencias | temporal | 0 de 3 |

Expliquen la diferencia usando las palabras transiente y persistente (Tanenbaum, cap. 4).

> La suscripción de auditoría era persistente. Su cola durable siguió disponible y acumuló los tres eventos mientras el suscriptor estaba desconectado. La suscripción de transferencias era transiente. Al desconectarse se eliminó su cola temporal, así que los eventos publicados durante ese intervalo no quedaron guardados para ese suscriptor.


## Paso 4. Flujo continuo, línea base

| Escenario | Recibidas | Perdidas | Latencia media (ms) | Latencia p95 (ms) | Jitter final (ms) |
|---|---|---|---|---|---|
| base | 600 | 0 | 1,0 | 1,2 | 0,2 |

## Paso 5. Falla provocada en el flujo, monitor pausado 5 segundos

| Escenario | FRESCURA_MS | Recibidas | Perdidas | Latencia media (ms) | Latencia p95 (ms) | Latencia máx (ms) | Jitter máx (ms) |
|---|---|---|---|---|---|---|---|
| pausa | 0 | 600 | 0 | 434,3 | 3616,2 | 5058,5 | 316,2 |
| pausa_frescura | 500 | 510 | 90 | 16,2 | 1,2 | 5049,4 | 580,3 |

¿Por qué la latencia máxima casi no cambia entre los dos escenarios, aunque la media y el p95 bajan mucho?

> El límite de 500 ms hizo que expiraran 90 lecturas que estaban esperando en la cola. Al descartar esas lecturas atrasadas, bajaron la latencia media y el p95. La latencia máxima se mantuvo cerca de cinco segundos porque una lectura ya entregada al monitor pudo quedar pendiente de confirmación durante toda la pausa. El límite de frescura solo se aplica a las lecturas que todavía esperan en la cola.

## Preguntas de cierre

1. En nuestro dominio, ¿qué datos se comportan como mensajes (cada uno importa) y cuáles como flujo (solo importa el más reciente)? Den un ejemplo de cada uno.

> Una transferencia confirmada se comporta como un mensaje porque cada operación debe quedar registrada para auditoría. Las mediciones del tiempo de respuesta de la pasarela se comportan como un flujo cuando se muestran en un panel en vivo, porque interesa conocer el estado más reciente del servicio.

2. Si mañana se agrega un nuevo consumidor de nuestros eventos, ¿qué hay que cambiar en el publicador? Justifiquen con el desacoplamiento de pub/sub.

> El publicador puede seguir enviando al mismo exchange con las mismas claves de ruteo. El nuevo consumidor crea su propia cola y la enlaza con las claves que le interesan. RabbitMQ distribuye los eventos según esos enlaces, así que el publicador no necesita conocer a sus consumidores.

3. ¿Qué parte de este laboratorio van a usar en la presentación del 4 de diciembre?

> Mostraríamos cómo un mismo evento de transferencia llega a auditoría y a transferencias. Después desconectaríamos ambos suscriptores y publicaríamos otro evento. Al reconectarlos, mostraríamos que auditoría recupera el evento desde su cola durable, mientras que transferencias vuelve a recibir únicamente los eventos publicados desde su reconexión.