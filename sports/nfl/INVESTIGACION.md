# NFL: cómo se analiza (investigación del 25 dic 2026)

Cómo leer las etiquetas:
- **[MÍO]** lo calculé con el archivo público de partidos. Se repite con `python -m sports.nfl.comprobar`.
- **[ESTUDIO]** trabajo académico. Leí resúmenes y extractos, no los artículos completos.
- **[WEB]** página o blog; no lo verifiqué.
- **[OPINIÓN]** mi recomendación. No está probada.

## En resumen
1. La línea de cierre es muy difícil de vencer. No hay ninguna ventaja demostrada para Duela en NFL.
2. Lo primero es guardar líneas, bajas y pronóstico antes de cada partido: después ya no se recuperan.
3. El quarterback titular es el dato que más puede mover una línea.
4. Con unos 16 partidos por semana, comprobar algo tarda como mínimo una temporada.

## 1. Datos gratuitos
| Qué | Dónde | Notas |
|---|---|---|
| Partidos, resultados, líneas, descanso, techo, viento, QB, entrenador (1999-hoy) | [games.csv de nflverse](https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv) | [MÍO] descargado y usado. La línea no trae hora ni casa. |
| Jugada por jugada con EPA, estadísticas de jugador y equipo | [nflverse-data](https://github.com/nflverse/nflverse-data/releases) | Se actualiza al terminar cada bloque de partidos ([calendario](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)). No la descargué. |
| Lesiones, plantillas, orden de suplentes, snaps | el mismo | Lesiones y plantillas: diario. Snaps: varias veces al día. La participación por jugada NO sale durante la temporada. |
| Marcador, líneas con apertura | ESPN `scoreboard?dates=AAAAMMDD` | No es un servicio oficial: puede cambiar sin aviso. Trae DraftKings. |
| Pronóstico del clima | [Open-Meteo](https://open-meteo.com/) | Gratis solo para uso no comercial. Sin clave. No probado aquí. |

Avisos:
- [WEB] El archivo de lesiones de nflverse [puede atrasarse](https://github.com/lilseancoc-png/stonks/pull/808), los de 2025 y 2026
  [ya no traen fecha](https://github.com/JustinGOrefice/SportsTools/pull/151) y los de 2025
  [tardaron más de un año en aparecer](https://github.com/nflverse/nflreadpy/issues/17). No depender solo de él.
- EPA = puntos esperados que suma cada jugada según down, distancia y posición. Es la base de casi todo análisis actual.

## 2. Reporte de lesiones
- [WEB] Para un partido de domingo, los equipos reportan [miércoles, jueves y viernes](https://www.webmd.com/fitness-exercise/sports-medicine/nfl-injury-report-explainer);
  el viernes dan el estado (fuera, dudoso, cuestionable).
- [WEB] La lista de inactivos sale [90 minutos antes](https://legionreport.com/nfl-inactive-list-explained/). Es la foto más importante del día.

## 3. Qué factores pesan

### Quarterback
- [WEB] Casas de apuestas encuestadas valoran a los mejores QB en
  [cerca de 7 puntos sobre su suplente](https://sports.yahoo.com/nfl/betting/article/oddsmakers-rank-all-32-nfl-starting-qbs-by-point-spread-value-how-valuable-is-lamar-jackson-to-the-spread-150837453.html);
  en muchos equipos la diferencia es bastante menor. Es opinión de expertos, no medición.
- [OPINIÓN] Medirlo con EPA por jugada de pase, acercando al promedio a quien tiene pocas jugadas.

### Eficiencia
- [WEB] La ofensiva se repite más que la defensa: [fiabilidad de temporada .78 contra .52](https://nflanalytic.com/explainer-nfl-predictive-analytics.html).
  Balones sueltos recuperados, goles de campo y récord en juegos cerrados son casi suerte (misma fuente).
- [OPINIÓN] Ajustar por rival y dar más peso a lo reciente.

### Localía
- [MÍO] Margen medio del local (sin sedes neutrales): 2015: 1.5 · 2016-18: 2.3 a 3.1 · 2019-20: casi 0 ·
  2021-25: 1.8 a 3.0 · 2026: 1.1. Cambia mucho de un año a otro.
- [ESTUDIO] Benz, Bliss y López estimaron [1.73 puntos en 2023](https://edgeinducedcohesion.blog/2026/11/24/home-ground-and-the-second-half-ball-measuring-two-structural-advantages-in-american-football/)
  (cita tomada de un blog que resume el estudio).
- [OPINIÓN] No fijar 3 puntos. Estimarla con las últimas temporadas y empezar cerca de 2.

### Descanso
- [ESTUDIO] La ventaja de venir de semana libre [casi desapareció desde 2011](https://arxiv.org/abs/2408.10867) (López y Bliss).
- [MÍO] 2011-2025: cuando un equipo tuvo 3 o más días extra de descanso, el resultado quedó en promedio a menos de 0.2 puntos de la línea.
  La línea ya lo considera.

### Clima
- [MÍO] Al aire libre 2015-2025, con viento de 10-19 mph las bajas salieron 58-59% (633 partidos) contra la línea de cierre.
  **Cuidado:** es el viento medido el día del partido, no el pronóstico que se conocía antes; además con 20+ mph
  (49 partidos) no hubo nada (50%). Es una pista para probar, no una ventaja.
- [ESTUDIO] Borghesi (1984-2004) halló que el mercado
  [no descontaba bien el mal clima](https://www.researchgate.net/publication/24071150_Weather_Biases_in_the_NFL_Totals_Market);
  [Paul (2017)](https://journals.sagepub.com/doi/full/10.1177/155862351701200102) halló que el viento baja los puntos,
  pero sin efecto significativo al apostar totales. Se contradicen.

## 4. Modelos
| Modelo | Para qué | Juicio |
|---|---|---|
| Elo con margen | Referencia mínima | [MÍO] Error de margen 10.17 (cierre 9.81; "local por 2" 10.97) |
| Elo + ajuste de QB | Mejora barata | [WEB] Método de [FiveThirtyEight/nfelo](https://towardsdatascience.com/improving-a-famous-nfl-prediction-model-1295a7022859) |
| Regresión con EPA ofensivo y defensivo ajustado por rival | Modelo principal | [OPINIÓN] El mejor balance entre simple y útil |
| Modelo de estados (la fuerza cambia en el tiempo) | Más fino | [ESTUDIO] Lo usan [López y colegas](https://arxiv.org/abs/2408.10867) (Glickman-Stern) |
| Simulación jugada por jugada o redes neuronales | — | [OPINIÓN] No al inicio: pocos partidos, fácil engañarse |

[MÍO] El Elo sencillo contra el spread: 50.6% en 2953 partidos; 51.3% cuando se separa 3+ puntos; 52.6% con 6+
(solo 211 casos, puede ser azar). Con momio 1.91 hace falta 52.4% para no perder.

[WEB] nfelo publica [su desempeño](https://www.nfeloapp.com/games/nfl-model-performance/): contra la apertura le va
bastante mejor que contra el cierre, donde su error casi empata con el de la línea. Son cifras del propio autor.

## 5. Mercados
- **Spread, total, ganador:** empezar aquí.
- **Números clave.** [MÍO] 2015-2025: 14.8% de los partidos terminan por 3 y 8.7% por 7; luego 6 (6.9%),
  14 (5.2%) y 10 (4.8%). Medio punto alrededor del 3 vale mucho. No usar una curva normal sin corregir esto.
- **Precisión del cierre.** [MÍO] Error medio 9.8 puntos en margen y 10.4 en total (desviación 12.7 y 13.2), sin sesgo
  apreciable. Un resultado lejos de la línea es normal.
- **Eficiencia.** [ESTUDIO] Spinosa: [eficiente en conjunto 1992-2012](https://scholarship.claremont.edu/cgi/viewcontent.cgi?article=2102&context=cmc_theses).
  Shank encontró [ineficiencias en ciertos subgrupos](https://link.springer.com/article/10.1007/s12197-018-9431-4).
  [Levitt](https://www.nber.org/papers/w9422) sostiene que las casas predicen mejor que los apostadores y aprovechan sus sesgos.
- **Props de jugador, cuartos, mitades.** [OPINIÓN] Dejarlos para después: sin historial gratuito de líneas no se
  puede medir nada. No encontré evidencia seria de que sean más fáciles.

## 6. Errores que hay que evitar
1. Usar información que no existía antes del partido (viento medido, QB que jugó, línea de cierre como dato de entrada).
2. Buscar tendencias ("locales no favoritos en diciembre") hasta que una sale bien. Con pocos partidos siempre sale alguna.
3. Juzgar con pocas semanas. Acertar 55% en 50 partidos no dice nada.
4. Ajustar y examinar con las mismas temporadas.
5. Tratar la línea de nflverse como si fuera la que había el martes: no trae hora.
6. Ignorar empates de spread ("push") y el precio del momio.
7. No considerar semanas finales: equipos ya clasificados o eliminados descansan titulares.
8. Creer porcentajes de blogs de apuestas. Ejemplo: varios afirman que con 20+ mph las bajas salen mucho;
   [MÍO] en 2015-2025 fue 50%.

## 7. Lo que no pude comprobar
- Descarga de lesiones y plantillas de nflverse (la de jugada por jugada ya se comprobó en la fase 2).
- ESPN en vivo con el programa (bloqueada). Vi su formato con una copia guardada del 24 dic.
- Open-Meteo, lesiones de ESPN para NFL y servicios de momios de pago o con clave.
- Si alguna casa ofrece momios descargables. Se asume que no: se capturan a mano.

## 8. Lo que salió al construir el modelo (fase 3, 25 dic 2026)
**[MÍO]** Ajustado con 2016-2022, examinado con 855 partidos de 2023-2025. Se repite con Modelo_NFL.cmd.

| Error medio en puntos | Margen | Total |
|---|---|---|
| Local por N / promedio de liga | 11.11 | 10.70 |
| Elo | 10.23 | — |
| Modelo EPA | 10.28 | 10.45 |
| Mezcla EPA+Elo | 10.22 | — |
| Línea de cierre | 9.79 | 10.12 |

- La [OPINIÓN] de la sección 4 (EPA como modelo principal) **no se confirmó para el margen**: no le gana al Elo.
- En total sí mejora al promedio de liga, pero queda lejos del cierre.
- Quitar las jugadas con el partido ya decidido no ayudó en 2016-2022.
- Dos ajustes quedaron en el borde de lo que se probó (freno de 300 jugadas y defensa x4). No se ampliaron porque
  ya se había mirado el examen.


## 9. Intento de mejora (25 dic 2026)
**[MÍO]** Script temporal (no incluido en el proyecto). Cada cambio se eligió solo con 2016-2022.
- Se probó: EPA de pase y de carrera por separado, % de jugadas positivas, equipos especiales, puntos ajustados por
  rival, descanso, rivalidad de división, ritmo, estadio techado, Elo con más opciones y combinaciones de todo.
- Margen elegido: EPA (freno 1000, defensa x2) + equipos especiales (freno 200, defensa x4) + descanso.
  En ajuste 10.02 contra 10.12 del Elo. En examen 2023-2025: **10.27 contra 10.23**; en 2026: 9.53 contra 9.48.
  No mejora. Se queda el Elo.
- Total elegido: EPA + puntos ajustados + estadio techado. Examen 10.39 contra 10.45 (mejora entre -0.01 y +0.13);
  2026: 10.97 contra 11.22 (entre +0.05 y +0.44). **Prometedor, pero no cumple la regla** en 2023-2025: no activado.
- Contra la línea de cierre (855 partidos), el candidato acertó 49.2% en handicap y 49.3% en total. Con momio 1.91
  hace falta 52.4%.
- 2023-2025 ya se miró dos veces.

## 10. Líneas alternas: favorito de 2.5 a 3.5 (1,052 partidos, 2015-2025)
| Línea del favorito | Gana la apuesta | Se devuelve | Momio justo |
|---|---|---|---|
| +6.5 | 78.2% | 0% | 1.28 |
| +2.5 | 64.0% | 0% | 1.56 |
| -2.5 | 53.7% | 0% | 1.86 |
| -3 | 44.4% | 9.3% | 2.04 |
| -3.5 | 44.4% | 0% | 2.25 |
| -7.5 | 28.9% | 0% | 3.46 |

Es historia agrupada, no un pronóstico de un partido concreto.

Fuentes: otros proyectos públicos llegan a lo mismo (Elo similar a EPA; el cierre gana):
https://github.com/josh-silverman/nfl-ats-predictor y https://github.com/lukahere007/nfl-game-forecasting .
Uno reporta gran avance al sumar quarterback: https://github.com/blainebehen/nfl-predictor .
Márgenes de líneas alternas: https://statz.ai/nfl/betting/alternate-lines-and-spreads

## 11. Quarterback y lesiones (fase 4, 25 dic 2026)
**[MÍO]** Elegido con 2016-2022 dejando fuera un año a la vez; regla fijada antes del examen.

| Margen (error medio) | 2023-2025 (855) | 2026 (225) | Cierre 2023-2025 |
|---|---|---|---|
| Elo | 10.23 | 9.48 | 9.79 |
| Elo + QB y bajas | 10.08 | 9.41 | 9.79 |

- Mejora en 2023-2025: entre 0.04 y 0.27 puntos. En 2026 va en la misma dirección, pero no es concluyente.
- Total de puntos: el ajuste por QB no pasó la regla (10.38 contra 10.45; entre -0.02 y 0.18).
- Contra la línea de cierre acertó 47.5% en 2023-2025 y 55.5% en 2026: **no hay ventaja demostrada**.
- Salvedades: se usa el QB que sí inició (algo optimista); 2023-2025 ya se había mirado; el "freno" elegido quedó en
  el borde de lo probado.

## 12. Probabilidades por línea (fase 5, 25 dic 2026)
**[MÍO]** Campana ajustada con 2016-2022 y corregida por números clave (ganar por 3 sale 2.6 veces más de lo que
daría una campana; por 7, 1.7). Revisión en 2023-2025 (855 partidos), líneas principal y a ±3.5 y ±7:
- La diferencia entre lo predicho y lo ocurrido fue de 4 puntos porcentuales o menos.
- Tiende a quedarse corta al predecir líneas 7 puntos por debajo (71% predicho, 75% ocurrido, margen desde la línea).
- Empate con línea de 3: 8.2% predicho, 10.6% ocurrido (123 partidos). Con línea de 7: 5.4% contra 4.5% (44).
