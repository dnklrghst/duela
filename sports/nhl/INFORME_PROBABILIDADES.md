# NHL H6: probabilidades de jugador (26 dic 2026)

Distribución elegida y ajustada con 2016-17 a 2022-23. Examen con 2023-24 a 2025-26; aparte, 2026-27. Para repetirlo:
Modelo_NHL.cmd.

## Qué salió
- Forma elegida: Poisson en goles y puntos; binomial negativa en tiros, asistencias, bloqueos y hits; empírica en
  atajadas. En goles, asistencias y puntos la diferencia entre Poisson y binomial es casi nula.
- Los 20 mercados (estadística y línea) le ganan en 2023-2026 a las dos referencias: en cuántos de sus últimos 10 y de
  sus últimos 82 partidos pasó el jugador esa línea. Los 20 quedan activos.
- Anotador (1 gol o más): lo dicho y lo que pasó difieren menos de 1.1 puntos en todos los tramos del examen con más
  de 300 casos.
- Hits en 2026-27: en probabilidad sí le gana al promedio largo, pero por muy poco (línea 0.5: intervalo desde 0.0002).

## Bandas que no se deben usar para picks
- Atajadas 20.5 entre 70% y 79% (dijo 76, pasó 79) y de 90% arriba (15 casos). Atajadas 24.5 de 80% arriba (31 casos).
- Asistencias 1.5 entre 50% y 69% y puntos 2.5 entre 60% y 69% (casi sin casos).

## Límites
- Las líneas son fijas de prueba, no de casas, y no hay momios: NO se sabe si hay ventaja. Todo es práctica.
- Supone que se sabe quién juega y qué portero abre. Las bajas no reparten minutos entre los demás.
- En 2026-27, anotadores de 45% arriba anotaron más de lo dicho, con solo 44 casos.
- Jugadores con menos de 10 partidos no tienen probabilidad.

## Tabla completa
```
Distribución de cada estadística (pérdida en 2021-22 y 2022-23; menos es mejor):
  tiros        binomial  poisson 0.48237  binomial 0.48230  empirica 0.48299
  goles        poisson   poisson 0.23753  binomial 0.23754  empirica 0.23786
  asistencias  binomial  poisson 0.34135  binomial 0.34135  empirica 0.34164
  puntos       poisson   poisson 0.31692  binomial 0.31692  empirica 0.31720
  bloqueos     binomial  poisson 0.41236  binomial 0.41209  empirica 0.41225
  hits         binomial  poisson 0.43606  binomial 0.43428  empirica 0.43471
  atajadas     empirica  poisson 0.58154  binomial 0.57628  empirica 0.56974

Pérdida logarítmica: menos es mejor. Intervalo positivo = Duela gana.
Examen 2023-24 a 2025-26
                    casos   Duela  últ.10  últ.82    dicho/pasó intervalo vs 10 | vs 82
tiros 1.5          147914  0.6083  0.6491  0.6174  0.455/ 0.442 +0.0396 +0.0421 | +0.0085 +0.0096  ACTIVO
tiros 2.5          147914  0.4665  0.5013  0.4751  0.239/ 0.232 +0.0336 +0.0360 | +0.0080 +0.0092  ACTIVO
tiros 3.5          147914  0.2917  0.3215  0.2992  0.115/ 0.110 +0.0288 +0.0307 | +0.0070 +0.0080  ACTIVO
goles 0.5          147914  0.3913  0.4242  0.3965  0.155/ 0.152 +0.0318 +0.0340 | +0.0047 +0.0056  ACTIVO
goles 1.5          147914  0.0773  0.1092  0.0822  0.018/ 0.017 +0.0312 +0.0325 | +0.0045 +0.0052  ACTIVO
asistencias 0.5    147914  0.5171  0.5567  0.5227  0.245/ 0.240 +0.0383 +0.0410 | +0.0052 +0.0061  ACTIVO
asistencias 1.5    147914  0.1549  0.1816  0.1599  0.041/ 0.042 +0.0259 +0.0275 | +0.0046 +0.0054  ACTIVO
puntos 0.5         147914  0.5927  0.6345  0.5991  0.356/ 0.347 +0.0404 +0.0434 | +0.0059 +0.0071  ACTIVO
puntos 1.5         147914  0.2643  0.2926  0.2699  0.089/ 0.089 +0.0273 +0.0294 | +0.0051 +0.0062  ACTIVO
puntos 2.5         147914  0.0820  0.1142  0.0868  0.019/ 0.020 +0.0314 +0.0331 | +0.0045 +0.0052  ACTIVO
bloqueos 0.5       147914  0.6193  0.6620  0.6263  0.507/ 0.506 +0.0414 +0.0440 | +0.0064 +0.0075  ACTIVO
bloqueos 1.5       147914  0.4320  0.4657  0.4390  0.211/ 0.211 +0.0326 +0.0350 | +0.0065 +0.0076  ACTIVO
bloqueos 2.5       147914  0.2295  0.2589  0.2359  0.084/ 0.083 +0.0285 +0.0303 | +0.0059 +0.0069  ACTIVO
hits 0.5           147914  0.5776  0.6068  0.5829  0.623/ 0.603 +0.0276 +0.0308 | +0.0046 +0.0062  ACTIVO
hits 1.5           147914  0.5190  0.5455  0.5266  0.329/ 0.325 +0.0248 +0.0280 | +0.0068 +0.0084  ACTIVO
hits 2.5           147914  0.3604  0.3847  0.3683  0.163/ 0.167 +0.0226 +0.0258 | +0.0073 +0.0087  ACTIVO
hits 3.5           147914  0.2233  0.2490  0.2302  0.079/ 0.083 +0.0241 +0.0270 | +0.0063 +0.0075  ACTIVO
atajadas 20.5        8142  0.5520  0.5942  0.5661  0.742/ 0.746 +0.0358 +0.0482 | +0.0098 +0.0186  ACTIVO
atajadas 24.5        8142  0.6695  0.7199  0.6962  0.524/ 0.520 +0.0436 +0.0570 | +0.0218 +0.0316  ACTIVO
atajadas 28.5        8142  0.5947  0.6446  0.6210  0.297/ 0.308 +0.0436 +0.0567 | +0.0213 +0.0310  ACTIVO

Calibración del lado más probable: dijo / pasó (casos). * = no cumple: no usar para picks.
tiros 1.5         55/56 (46513)  65/66 (47276)  75/76 (37437)  84/84 (15366)  92/92 (1322)
tiros 2.5         55/55 (20922)  65/65 (23730)  75/76 (27778)  86/86 (41789)  94/94 (33695)
tiros 3.5         55/56 (4383)  66/67 (7969)  76/76 (15576)  86/86 (31898)  96/96 (88088)
goles 0.5         57/56 (1472)  66/66 (11344)  76/76 (29479)  85/86 (55798)  94/94 (49821)
goles 1.5         88/90 (1014)  98/98 (146900)
asistencias 0.5   55/55 (14267)  66/65 (26143)  75/76 (46686)  85/85 (54474)  92/91 (6344)
asistencias 1.5   58/100 (3)*  67/63 (186)*  76/76 (1116)  87/86 (11814)  97/97 (134795)
puntos 0.5        55/56 (42975)  65/67 (41419)  75/77 (44067)  83/85 (19099)  91/90 (354)
puntos 1.5        56/54 (766)  66/65 (2295)  76/75 (12020)  86/85 (33293)  96/96 (99540)
puntos 2.5        69/67 (3)*  77/77 (304)  87/87 (2677)  98/98 (144930)
bloqueos 0.5      55/55 (45110)  65/65 (51877)  74/74 (37122)  84/84 (13307)  91/91 (498)
bloqueos 1.5      55/55 (23575)  65/65 (17600)  75/76 (14106)  86/86 (38321)  94/93 (54312)
bloqueos 2.5      56/56 (1840)  66/66 (6451)  76/76 (14609)  85/86 (20688)  97/97 (104326)
hits 0.5          55/55 (44394)  65/64 (36873)  75/75 (32474)  85/85 (25332)  93/94 (8841)
hits 1.5          55/56 (32669)  65/66 (29861)  75/76 (31932)  85/86 (32937)  94/94 (20515)
hits 2.5          55/55 (12006)  65/65 (14962)  75/75 (19797)  85/85 (29383)  96/96 (71766)
hits 3.5          55/54 (3065)  66/65 (5010)  76/75 (9726)  86/85 (22365)  97/97 (107748)
atajadas 20.5     69/68 (4141)  76/79 (2267)*  84/86 (1719)  90/87 (15)*
atajadas 24.5     54/56 (6277)  64/66 (1328)  74/74 (506)  81/74 (31)*
atajadas 28.5     55/54 (1064)  64/62 (1578)  76/75 (5500)

Anotador (1 gol o más): dijo / pasó
  desde  0%:   4.0% /   3.6%  (15072)
  desde  5%:   7.3% /   6.7%  (34809)
  desde 10%:  12.4% /  11.9%  (31238)
  desde 15%:  17.4% /  16.7%  (24608)
  desde 20%:  22.4% /  22.5%  (17572)
  desde 25%:  27.3% /  27.5%  (11851)
  desde 30%:  32.3% /  33.3%  (7584)
  desde 35%:  37.1% /  37.0%  (3719)
  desde 40%:  41.9% /  42.3%  (1091)
  desde 45%:  47.0% /  46.8%  (314)
  desde 50%:  51.8% /  50.0%  (56)

Partidos nuevos 2026-27
                    casos   Duela  últ.10  últ.82    dicho/pasó intervalo vs 10 | vs 82
tiros 1.5           21047  0.6089  0.6502  0.6162  0.431/ 0.424 +0.0380 +0.0447 | +0.0060 +0.0085
tiros 2.5           21047  0.4533  0.4883  0.4641  0.218/ 0.215 +0.0320 +0.0381 | +0.0094 +0.0123
tiros 3.5           21047  0.2712  0.3014  0.2793  0.101/ 0.097 +0.0278 +0.0328 | +0.0068 +0.0093
goles 0.5           21047  0.3985  0.4317  0.4043  0.157/ 0.155 +0.0300 +0.0361 | +0.0047 +0.0069
goles 1.5           21047  0.0827  0.1140  0.0873  0.018/ 0.019 +0.0292 +0.0331 | +0.0037 +0.0055
asistencias 0.5     21047  0.5236  0.5650  0.5287  0.247/ 0.248 +0.0380 +0.0447 | +0.0038 +0.0065
asistencias 1.5     21047  0.1535  0.1808  0.1587  0.042/ 0.042 +0.0255 +0.0293 | +0.0041 +0.0064
puntos 0.5          21047  0.5961  0.6392  0.6020  0.358/ 0.355 +0.0385 +0.0476 | +0.0044 +0.0075
puntos 1.5          21047  0.2687  0.2985  0.2754  0.091/ 0.092 +0.0271 +0.0324 | +0.0053 +0.0079
puntos 2.5          21047  0.0845  0.1174  0.0896  0.019/ 0.021 +0.0308 +0.0350 | +0.0041 +0.0060
bloqueos 0.5        21047  0.6285  0.6721  0.6344  0.490/ 0.482 +0.0404 +0.0468 | +0.0044 +0.0073
bloqueos 1.5        21047  0.4120  0.4457  0.4186  0.193/ 0.185 +0.0303 +0.0373 | +0.0049 +0.0081
bloqueos 2.5        21047  0.1992  0.2303  0.2047  0.072/ 0.066 +0.0286 +0.0334 | +0.0040 +0.0069
hits 0.5            21047  0.5738  0.6052  0.5754  0.609/ 0.593 +0.0277 +0.0351 | +0.0002 +0.0032
hits 1.5            21047  0.5008  0.5302  0.5028  0.318/ 0.319 +0.0255 +0.0335 | +0.0004 +0.0035
hits 2.5            21047  0.3433  0.3730  0.3468  0.158/ 0.163 +0.0263 +0.0329 | +0.0019 +0.0050
hits 3.5            21047  0.2076  0.2370  0.2109  0.077/ 0.079 +0.0271 +0.0320 | +0.0017 +0.0048
atajadas 20.5        1139  0.6229  0.6726  0.6362  0.694/ 0.683 +0.0292 +0.0713 | +0.0033 +0.0247
atajadas 24.5        1139  0.6882  0.7237  0.7015  0.461/ 0.459 +0.0192 +0.0526 | +0.0042 +0.0231
atajadas 28.5        1139  0.5382  0.5709  0.5666  0.236/ 0.231 +0.0173 +0.0491 | +0.0203 +0.0366

Anotador (1 gol o más): dijo / pasó
  desde  0%:   4.0% /   4.4%  (1798)
  desde  5%:   7.3% /   6.3%  (5025)
  desde 10%:  12.5% /  12.4%  (4527)
  desde 15%:  17.4% /  17.7%  (3364)
  desde 20%:  22.3% /  21.3%  (2895)
  desde 25%:  27.2% /  28.6%  (1830)
  desde 30%:  32.1% /  31.8%  (903)
  desde 35%:  37.3% /  36.5%  (469)
  desde 40%:  41.9% /  41.7%  (192)
  desde 45%:  46.9% /  56.4%  (39)
  desde 50%:  51.7% /  80.0%  (5)

20 de 20 mercados activos.
Líneas fijas de prueba, sin momios: no mide nada contra casas. Todo es práctica.
```
