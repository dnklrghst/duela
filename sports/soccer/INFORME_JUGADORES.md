# Soccer S6: proyecciones de jugador (27 dic 2026)

## Qué se proyecta
Goles, asistencias, tiros, tiros a puerta, faltas cometidas y atajadas del portero.
Minutos esperados (según titular o suplente) por lo que produce cada 90 minutos, ajustado por rival y por local o
visita. Con pocos minutos, el jugador se acerca al promedio de su posición.

## Límite principal: una sola temporada
La fuente de jugadores (open-matchday) solo tiene 2026-27. No se pudo usar el corte normal del plan (ajuste hasta
2022-23, examen 2023-2026): se ajustó con partidos antes del 1 de noviembre de 2026 y se examinó con los de después.
Son menos de dos meses de examen.

## Examen
Error = promedio del cuadrado de la falla; menos es mejor. Activo = gana a los DOS promedios con el intervalo del 90%.

```
Jugadores: 66516 apariciones, 2026-01-22 a 2026-12-26. Ajuste antes de 2026-11-01, examen desde esa fecha. Error = promedio del cuadrado de la falla (menos es mejor).
  dato          casos   Duela  Últimos5  Temporada  con alineación  dijo/pasó    estado
  goles         18860   0.1065   0.1233    0.1128      0.1056       0.10/ 0.10  ACTIVO
  asistencias   18860   0.0735   0.0857    0.0785      0.0730       0.07/ 0.07  ACTIVO
  tiros         18860   1.2936   1.4534    1.3559      1.1958       0.99/ 1.00  ACTIVO
  puerta        18860   0.3767   0.4242    0.3927      0.3640       0.33/ 0.33  ACTIVO
  faltas        18860   0.9324   1.0579    0.9819      0.8715       0.80/ 0.82  ACTIVO
  atajadas       1277   3.8272   4.6585    4.2789      3.8128       3.03/ 3.19  ACTIVO
```

Los seis datos quedan activos. La mejora contra el promedio de temporada es de 4% a 11%: es real en esta muestra,
pero pequeña.

## Cómo leerlo
- Es un promedio "si juega", no una probabilidad. 0.30 goles no es 30% de anotar (eso es S7).
- El examen solo cuenta a quien sí jugó.
- «Con alineación» es el error sabiendo quién fue titular.
- Sin líneas de jugador no se puede saber si hay ventaja contra una casa.

## Sin comprobar
- Las alineaciones de ESPN nunca se han visto: si sus nombres no coinciden (menos de 7 titulares reconocidos), la
  página las ignora y dice «sin alineación confirmada».
- No probado en Windows ni en un celular real.
