# NHL H2: examen del modelo de partido (26 dic 2026)

Ajuste con 2016-17 a 2022-23 (2010-11 a 2015-16 solo de arranque). Examen con 2023-24 a 2025-26 (4,192 partidos).
Prueba aparte con 2026-27 (600 partidos, hasta el 22 dic). Incluye playoffs. Cada fecha usa solo lo anterior.
Para repetirlo: Modelo_NHL.cmd.

Error cuadrático medio (menos es mejor). Para ganador: pérdida logarítmica.

| Examen 2023-2026 | Liga | Equipo | Elo | Modelo | Se usa |
|---|---|---|---|---|---|
| Goles de cada equipo (60 min) | 3.015 | 2.953 | - | 2.927 | Modelo |
| Total de goles (final) | 5.326 | 5.325 | - | 5.305 | Promedio del equipo |
| Diferencia de goles (final) | 6.805 | 6.542 | 6.507 | 6.458 | Modelo |
| Ganador | 0.6903 | 0.6743 | 0.6729 | 0.6703 | Elo |
| Acierto del ganador | 54.1% | 57.5% | 57.3% | 58.3% | |

Regla: el modelo se usa solo si todo el intervalo del 90% de su mejora sobre cada referencia es positivo.
- Total: la mejora no es concluyente (contra la liga, entre -0.015 y +0.059). El total casi no se puede predecir:
  el promedio del equipo apenas iguala al de la liga.
- Ganador: contra Elo la mejora queda entre -0.0001 y +0.0053. Por muy poco no es concluyente.
- 2026-27 da la misma lectura (goles y diferencia ganan claro; total y ganador sin demostrar).

## Cómo está armado
- Goles en 3 periodos sin portería vacía: ataque y defensa (45% goles, 55% tiros), localía reciente de la liga,
  partidos seguidos (-0.08 goles propios, +0.06 del rival) y portero.
- Portería vacía: aparte, con la frecuencia reciente. Examen: dicho 0.37 por partido, pasó 0.38.
- Prórroga y penales: aparte, 1 gol para el ganador; penales = volado. Examen: dicho 22.1%, pasó 22.1%.

## Límites
- El examen usa al portero que SÍ inició. Sin ese dato el modelo empeora un poco (goles por equipo 2.929 contra
  2.927), y esa mejora por portero no es concluyente en 2023-2026 (sí en 2026-27).
- Todavía no descuenta lesionados ni bajas de jugadores.
- Dos ajustes quedaron en el extremo de lo probado (arrastre 0.9 y freno del portero 4000). No se ampliaron
  después de ver el examen.
- Sin líneas históricas: no hay ninguna ventaja demostrada contra el mercado.
