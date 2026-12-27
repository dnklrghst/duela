# Soccer S2: examen del modelo de goles (26 dic 2026)

**Cerrado el 27 dic:** Liga MX y Argentina se repitieron en la compu del usuario con los datos corregidos. Europa
coincide. Total: **16 de 77** mercados activos; Liga MX y Argentina, ninguno. Que entren ascendidos, tiros a puerta
y la corrección de marcadores se decidió mirando el examen: el resultado puede ser algo optimista.

Ajuste con temporadas hasta 2022-23 (la primera guardada de cada liga solo de arranque). Examen con 2023-24 a
2025-26. Prueba aparte con 2026-27. Cada fecha usa solo lo anterior. Para repetirlo: Modelo_SOCCER.cmd.

## Resultado
- Activos: **16 de 77** mercados (11 ligas x 7). Activo = le gana a las TRES referencias (promedio de liga, promedio
  del equipo y Elo) con todo el intervalo del 90%. Lo demás está "no demostrado" y no se debe mostrar como modelo.
- En 2026-27, de esos 16, 9 siguen ganando a las tres (sin intervalo). Son pocos partidos: no confirma ni descarta.
- Contra los momios históricos (solo como vara) el mercado sale mejor, como se esperaba.
- Liga MX: **ningún mercado activo**. El promedio del equipo y Elo quedan casi igual de bien.

## Error promedio de los 7 mercados en el examen (pérdida logarítmica; menos es mejor)

| Liga | Partidos | Modelo | Liga | Equipo | Elo | Activos |
|---|---|---|---|---|---|---|
| Liga MX | 1017 | 0.5598 | 0.5673 | 0.5600 | 0.5588 | ninguno |
| Argentina | 1673 | 0.4933 | 0.4984 | 0.4959 | 0.4956 | ninguno |
| Premier League | 1140 | 0.5487 | 0.5672 | 0.5571 | 0.5545 | equipo 2.5 |
| Championship | 1666 | 0.5340 | 0.5414 | 0.5358 | 0.5364 | ninguno |
| LaLiga | 1140 | 0.5283 | 0.5546 | 0.5358 | 0.5375 | total 1.5, total 2.5, total 3.5, total 4.5, equipo 1.5, equipo 2.5 |
| Serie A | 1140 | 0.5324 | 0.5497 | 0.5361 | 0.5344 | equipo 2.5 |
| Bundesliga | 918 | 0.5582 | 0.5832 | 0.5640 | 0.5658 | equipo 1.5, equipo 2.5 |
| Ligue 1 | 918 | 0.5602 | 0.5758 | 0.5626 | 0.5650 | equipo 2.5 |
| Eredivisie | 918 | 0.5424 | 0.5709 | 0.5511 | 0.5484 | total 3.5, equipo 1.5, equipo 2.5 |
| Primeira Liga | 918 | 0.5332 | 0.5667 | 0.5431 | 0.5376 | equipo 2.5 |
| Pro League de Bélgica | 936 | 0.5504 | 0.5672 | 0.5556 | 0.5544 | equipo 1.5 |

Total = goles del partido más de X. Equipo = goles de un equipo más de X (local y visita juntos).

## Calibración (dijo / pasó, %, las 11 ligas)

| Mercado | Examen | 2026-27 |
|---|---|---|
| total 1.5 | 74.4 / 75.0 | 74.0 / 76.5 |
| total 2.5 | 49.9 / 50.7 | 49.5 / 53.4 |
| total 3.5 | 28.8 / 28.7 | 28.6 / 32.4 |
| total 4.5 | 14.4 / 13.8 | 14.4 / 16.3 |
| equipo 0.5 | 71.8 / 72.6 | 71.7 / 74.2 |
| equipo 1.5 | 38.1 / 38.3 | 37.9 / 40.8 |
| equipo 2.5 | 16.3 / 15.9 | 16.1 / 17.0 |

En 2026-27 está cayendo algo más de gol del que dice el modelo.

## Vara: momios históricos en el examen (pérdida logarítmica)

| Liga | Total 2.5 Modelo / mercado | Ganador Modelo / mercado | Partidos con momio |
|---|---|---|---|
| Liga MX | sin dato | 0.9995 / 0.9809 | 1016 |
| Argentina | sin dato | 1.0659 / 1.0552 | 1673 |
| Premier League | 0.6748 / 0.6713 | 0.9771 / 0.9661 | 1140 |
| Championship | 0.6914 / 0.6845 | 1.0432 / 1.0283 | 1654 |
| LaLiga | 0.6705 / 0.6655 | 0.9724 / 0.9554 | 1140 |
| Serie A | 0.6903 / 0.6863 | 0.9850 / 0.9674 | 1140 |
| Bundesliga | 0.6507 / 0.6429 | 0.9851 / 0.9623 | 918 |
| Ligue 1 | 0.6850 / 0.6762 | 0.9983 / 0.9820 | 917 |
| Eredivisie | 0.6613 / 0.6579 | 0.9523 / 0.9434 | 918 |
| Primeira Liga | 0.6733 / 0.6678 | 0.9310 / 0.9188 | 918 |
| Pro League de Bélgica | 0.6857 / 0.6824 | 1.0094 / 0.9995 | 935 |

## Qué factores entran (mejora en el examen, error de goles; positivo = ayuda)

| Factor | Mejora | Intervalo 90% | Entra |
|---|---|---|---|
| descanso | +0.00002 | -0.00014 a +0.00017 | no |
| ascendidos | +0.00056 | +0.00030 a +0.00080 | sí |
| tiros a puerta | +0.00527 | +0.00380 a +0.00676 | sí |
| corrección de marcadores bajos | +0.00111 | +0.00047 a +0.00174 | sí |

## Cómo está armado
- Goles esperados = promedio reciente de local o visita de la liga x ataque propio x defensa del rival.
- Ataque y defensa aprenden de goles y tiros a puerta (el peso lo elige cada liga).
- Ascendidos: punto de partida propio por liga. Marcador: Poisson con corrección Dixon-Coles.
- Liga MX "lo reciente contra la historia": se eligió aprender despacio, conservar 90% entre temporadas y ningún
  freno extra entre torneos.

## Límites
- El descanso solo cuenta partidos de liga (no ve copas ni torneos internacionales).
- No probado: altitud, bajas, alineaciones, cambio de técnico, liguilla, ida y vuelta, clásicos, árbitro ni equipos
  sin nada en juego.
- En liguillas y eliminatorias no se comprobó partido por partido que el marcador viejo sea a 90 minutos.
- Son 77 comparaciones: alguna puede salir "activa" por suerte.
- Sin líneas guardadas para medir: ninguna ventaja demostrada contra el mercado. Todo es práctica.
