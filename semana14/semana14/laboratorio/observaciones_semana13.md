# Observaciones Semana 13, equipo ____________

Fecha 20-11-2026. Integrantes ______________________

## Entorno

- CPU asignadas a Docker en el notebook donde se midió 16
- Sistema operativo windows

## Paso 2. Persistencia

- Mensajes publicados con el procesador apagado 20
- Mensajes que llegaron después de reiniciar el broker 20
- ¿Por qué no se perdieron? Nombren las dos condiciones que tuvieron que cumplirse.
  - La cola era durable (`durable=True`).
  - Los mensajes eran persistentes (`delivery_mode=2`).

## Paso 3. Reentrega

- Réplica que mataron e id del mensaje que tenía a medio procesar: procesador-2, mensaje id=2.
- ¿En qué réplica reapareció y con qué marca? En procesador-1, con la marca REENTREGADO.
- Con AUTO_ACK=1, de 12 mensajes ¿cuántos terminaron? ¿Dónde quedaron los otros? Terminaron 8 mensajes y se perdieron 4 (id 1, 4, 7 y 10), porque RabbitMQ los consideró confirmados al entregarlos a la réplica que fue eliminada.
- ¿Qué semántica de la semana 11 (maybe, at-least-once, at-most-once) vieron en cada caso? Con AUTO_ACK=0 se observó at-least-once y con AUTO_ACK=1 se observó at-most-once.

## Paso 4 y 5. Speedup

Peguen la tabla que imprime `graficar.py`.

```
  p  corridas    T(p) s    S(p)    E(p)  Karp-Flatt
  1         1     19.10    1.00    1.00           -
  2         1     10.41    1.83    0.92       0.090
  3         1      7.31    2.61    0.87       0.074
  4         1      5.54    3.45    0.86       0.054
```

- ¿Con cuántos workers deja de mejorar el tiempo? No se observó un estancamiento entre 1 y 4 workers, aunque la mejora es cada vez menor.
- ¿Coincide con la cantidad de CPU de Docker? No se alcanzó el límite de las 16 CPU asignadas a Docker, ya que solamente se probaron hasta 4 workers.