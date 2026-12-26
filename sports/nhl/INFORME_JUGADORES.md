# NHL H5: proyecciones de jugador (26 dic 2026)

Ajustes elegidos con 2016-17 a 2022-23. Examen con 2023-24 a 2025-26; aparte, 2026-27. Para repetirlo: Modelo_NHL.cmd.

## Qué salió
- Las 8 proyecciones (minutos, tiros, goles, asistencias, puntos, bloqueos, hits y atajadas) le ganan en 2023-2026
  a las dos referencias: promedio del jugador en sus últimos 10 y en sus últimos 82 partidos.
- La ventaja sobre el promedio de 82 es chica en goles, asistencias y puntos (cerca de 1% menos de error al cuadrado).
- Hits en 2026-27: le gana al promedio de 10, pero NO demostrado contra el de 82. Vigilar en H6.
- Arena: cada estadio anota distinto (hits de 0.92 a 1.08; bloqueos de 0.95 a 1.05), pero corregir por eso no mejoró
  la proyección en el examen. Apagado.
- Power play aparte para goles: no aportó. Apagado.
- Puntos en power play: NO se hacen. La fuente solo trae goles en PP, sin minutos ni asistencias en PP.

## Cómo está armado
- Minutos: promedio con más peso a lo reciente. Producción por segundo del jugador, frenada hacia la de su posición.
- Se ajusta por lo que permite el rival y por localía. Goles salen de sus tiros por su puntería.
- Puntos = goles + asistencias.
- Atajadas: tiros esperados del rival x porcentaje de atajadas del portero, x 0.97 porque a veces sacan al abridor.
  Ese 0.97 se midió en 2017-2023, pero se agregó DESPUÉS de ver que el examen salía alto (26.1 dicho, 25.0 pasó).

## Límites
- El examen supone que se sabe quién juega y qué portero abre.
- Las bajas solo quitan al que no juega: no reparten sus minutos entre los demás.
- Jugadores con menos de 10 partidos no tienen proyección.
- Apagar arena y power play se decidió viendo el examen.
- Tiros y goles salen un poco altos (1.66 dicho contra 1.61; 0.177 contra 0.171).
- No hay líneas de jugador: nada de esto demuestra ventaja. Todo es práctica.

## Tabla completa
```
Error cuadrático medio: menos es mejor. Intervalo positivo = Duela gana.
Examen 2023-24 a 2025-26
                casos    Duela  últ. 10  últ. 82    dicho/pasó intervalo vs 10 | vs 82
minutos        147914   6.3747   6.7490   7.8589 16.648/16.635 +0.3562 +0.3918 | +1.4291 +1.5356  ACTIVO
tiros          147914   1.7832   1.9278   1.8185  1.662/ 1.607 +0.1396 +0.1495 | +0.0328 +0.0380  ACTIVO
goles          147914   0.1712   0.1868   0.1730  0.177/ 0.171 +0.0150 +0.0161 | +0.0016 +0.0020  ACTIVO
asistencias    147914   0.2890   0.3148   0.2919  0.295/ 0.288 +0.0249 +0.0268 | +0.0026 +0.0033  ACTIVO
puntos         147914   0.4576   0.4978   0.4631  0.472/ 0.460 +0.0386 +0.0419 | +0.0048 +0.0062  ACTIVO
bloqueos       147914   0.9362   1.0143   0.9524  0.844/ 0.848 +0.0751 +0.0812 | +0.0147 +0.0175  ACTIVO
hits           147914   1.5684   1.6419   1.6032  1.255/ 1.251 +0.0640 +0.0820 | +0.0308 +0.0387  ACTIVO
atajadas         8142  50.2832  56.1496  54.1484 25.417/25.003 +5.2269 +6.4878 | +3.3803 +4.3227  ACTIVO

Partidos nuevos 2026-27
                casos    Duela  últ. 10  últ. 82    dicho/pasó intervalo vs 10 | vs 82
minutos         21047   6.1720   6.5680   7.6903 16.668/16.615 +0.3504 +0.4427 | +1.3818 +1.6489
tiros           21047   1.6622   1.8013   1.6953  1.569/ 1.532 +0.1285 +0.1507 | +0.0282 +0.0384
goles           21047   0.1771   0.1933   0.1793  0.179/ 0.176 +0.0146 +0.0176 | +0.0017 +0.0027
asistencias     21047   0.2940   0.3214   0.2971  0.298/ 0.298 +0.0245 +0.0301 | +0.0024 +0.0039
puntos          21047   0.4697   0.5141   0.4761  0.477/ 0.473 +0.0395 +0.0492 | +0.0046 +0.0084
bloqueos        21047   0.8332   0.9132   0.8472  0.786/ 0.765 +0.0735 +0.0863 | +0.0111 +0.0169
hits            21047   1.4215   1.5074   1.4200  1.225/ 1.217 +0.0671 +0.1041 | -0.0084 +0.0049
atajadas         1139  43.8918  49.9191  48.2851 23.810/23.645 +4.4942 +7.6091 | +3.3454 +5.4542

¿Aporta? (positivo = mejora; solo se usa si todo el intervalo es positivo)
  hits      corregir por arena  mejora -0.00060, entre -0.00280 y +0.00185
  bloqueos  corregir por arena  mejora -0.00061, entre -0.00097 y -0.00022
  goles     power play aparte   mejora -0.00006, entre -0.00009 y -0.00002

Supone que se sabe quién juega. No mide nada contra casas: todo es práctica.
```
