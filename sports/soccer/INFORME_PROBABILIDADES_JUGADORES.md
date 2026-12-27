# Soccer S7: probabilidades de jugador (27 dic 2026)

Para repetirlo: Modelo_SOCCER.cmd. Todavía no se ve en la página (eso es S8).

## Qué hay
Goles (anotador), asistencias, gol o asistencia, tiros, tiros a puerta, faltas cometidas y recibidas, tarjeta y
atajadas. Gol o asistencia, faltas recibidas y tarjeta no estaban en S6: usan la misma fórmula, ajustada solo con
partidos antes de noviembre.

## Cómo se examinó
Ajuste antes del 1 de noviembre de 2026; examen del 1 de noviembre al 26 de diciembre, con jugadores que ya tenían 8
partidos. Se compara contra tres referencias: sus últimos 5 partidos, todos sus partidos y lo que hacen los de su
posición en la liga. No es el corte 2023-2026 del plan porque de jugadores solo hay esta temporada.

## Qué salió
- Los 22 mercados ganan a las tres referencias, con y sin alineación. Varias ventajas son pequeñas.
- Ganar a las referencias no basta: cada porcentaje se muestra solo si su banda tiene 200 casos o más, se equivoca
  menos de 3 puntos y menos de la quinta parte de lo dicho (un 5% que sale 7% no sirve).
- Contando cada línea de prueba de cada jugador del examen: se podría mostrar el 63% sin alineación y el 69% con
  ella. El resto sale «sin calibrar». Muchas de las mostradas son líneas altas con porcentaje muy bajo.
- En tiros, puerta y recibidas las bandas altas suelen quedarse cortas: pasó más de lo que Duela dijo.

## Qué tan firme es la calibración
Las bandas se marcaron mirando el mismo examen, así que se ven mejor de lo que serán. Prueba aparte: de las bandas
que cumplían en noviembre (y tenían 200 casos en diciembre), seguían cumpliendo en diciembre 53 de 64 sin alineación
y 57 de 72 con ella. O sea, cerca de 1 de cada 5 puede fallar. Confirmar con partidos de 2027.

## Límites
- Todo supone que el jugador SÍ juega.
- La calibración es de todos los jugadores juntos, no de cada uno.
- Líneas fijas de prueba, sin momios: no se sabe si hay ventaja. Práctica.
- Con menos de 8 partidos no se da porcentaje.
- En partidos con prórroga no se pudo comprobar que los tiros y faltas de la fuente sean solo de los 90 minutos.
- Sin probar: Windows, alineaciones reales de ESPN.

## Tabla completa
```
Jugadores: ajuste antes de 2026-11-01, examen desde esa fecha hasta 2026-12-26, jugadores con 8 partidos o más.
Pérdida logarítmica: menos es mejor. Supone que el jugador juega.

Sin alineación confirmada
  mercado           casos    Duela   Últ.5 Temporada Posición  dijo/pasó      estado
  goles 0.5         14597   0.2920  0.3322    0.3064   0.3033    9.8/  9.9%   ACTIVO
  goles 1.5         14597   0.0515  0.1206    0.0802   0.0546    0.9/  1.1%   ACTIVO
  asistencias 0.5   14597   0.2511  0.2904    0.2665   0.2556    7.1/  7.2%   ACTIVO
  tiros 0.5         14597   0.6076  0.6639    0.6336   0.6592   55.5/ 55.8%   ACTIVO
  tiros 1.5         14597   0.5063  0.5523    0.5278   0.5582   27.3/ 28.0%   ACTIVO
  tiros 2.5         14597   0.3298  0.3752    0.3479   0.3720   12.7/ 13.7%   ACTIVO
  tiros 3.5         14597   0.1916  0.2420    0.2099   0.2183    5.3/  6.3%   ACTIVO
  puerta 0.5        14597   0.5244  0.5725    0.5408   0.5518   26.5/ 26.8%   ACTIVO
  puerta 1.5        14597   0.2209  0.2672    0.2378   0.2358    6.5/  7.2%   ACTIVO
  faltas 0.5        14597   0.6664  0.7338    0.6906   0.6919   53.0/ 53.5%   ACTIVO
  faltas 1.5        14597   0.4994  0.5476    0.5200   0.5234   21.0/ 21.6%   ACTIVO
  faltas 2.5        14597   0.2474  0.2884    0.2635   0.2590    7.1/  7.2%   ACTIVO
  atajadas 1.5       1084   0.4975  0.5698    0.5330   0.5102   78.6/ 79.4%   ACTIVO
  atajadas 2.5       1084   0.6579  0.7451    0.6991   0.6822   58.1/ 57.0%   ACTIVO
  atajadas 3.5       1084   0.6413  0.7352    0.6972   0.6653   38.2/ 38.3%   ACTIVO
  atajadas 4.5       1084   0.5222  0.5938    0.5608   0.5426   22.8/ 23.7%   ACTIVO
  gol_asis 0.5      14597   0.4066  0.4490    0.4237   0.4227   15.8/ 16.0%   ACTIVO
  recibidas 0.5     14597   0.6539  0.7118    0.6778   0.6934   49.2/ 50.4%   ACTIVO
  recibidas 1.5     14597   0.4731  0.5162    0.4908   0.5104   20.2/ 21.0%   ACTIVO
  recibidas 2.5     14597   0.2498  0.2904    0.2642   0.2719    7.3/  7.9%   ACTIVO
  tarjeta 0.5       14597   0.4121  0.4606    0.4409   0.4165   14.6/ 14.8%   ACTIVO
Bandas de «más de»: dijo/pasó (casos). * = sin calibrar: no se muestra ese porcentaje.
  goles 0.5        3.8/3.5 (3836)  7.2/6.4 (5945)  12.7/13.0 (2123)  17.4/18.2 (1071)  24.9/27.9 (1622)
  goles 1.5        0.9/1.1 (14597)*
  asistencias 0.5  3.7/3.6 (3666)  7.4/7.5 (9381)  12.7/13.6 (1550)
  tiros 0.5        29.2/22.7 (348)*  35.6/32.9 (2860)  44.7/43.1 (3236)  54.4/56.0 (2465)  65.6/66.3 (2128)  74.4/78.2 (2172)*  84.8/89.3 (1388)*
  tiros 1.5        8.0/6.8 (1494)  12.4/11.9 (3484)  17.1/16.7 (1541)  24.6/24.9 (2732)  35.6/36.1 (1923)  44.5/48.3 (1579)*  55.2/58.7 (935)*  65.8/69.6 (909)*
  tiros 2.5        3.3/3.1 (5566)  7.8/7.2 (3040)  12.4/13.7 (1144)  17.4/18.9 (1701)  24.0/26.8 (1563)  34.9/39.8 (885)*  44.7/51.7 (698)*
  tiros 3.5        1.8/1.8 (9693)  7.2/9.0 (2761)*  12.4/15.6 (729)*  17.5/23.2 (570)*  25.1/30.0 (844)*
  puerta 0.5       12.2/11.2 (3275)  17.3/16.1 (2748)  24.0/24.1 (3446)  35.2/35.4 (2714)  44.5/48.5 (1153)*  55.1/59.9 (1261)*
  puerta 1.5       2.3/2.1 (8078)  7.5/7.9 (3676)  12.1/13.7 (1248)  17.4/21.5 (744)*  23.8/29.8 (851)*
  faltas 0.5       38.1/34.3 (831)*  45.4/45.0 (5136)  54.1/53.9 (4805)  64.0/67.2 (3254)*  71.3/76.2 (571)*
  faltas 1.5       13.2/10.9 (3426)  17.7/18.5 (4562)  24.0/25.3 (4649)  34.3/37.1 (1664)  40.7/50.0 (296)*
  faltas 2.5       3.6/3.3 (4445)  6.7/6.8 (7510)  12.2/12.8 (1766)  17.1/19.3 (876)
  atajadas 1.5     56.1/72.2 (18)*  66.2/67.9 (140)*  75.6/77.1 (411)  84.4/83.7 (459)  91.5/92.9 (56)*
  atajadas 2.5     27.8/37.5 (8)*  36.7/38.6 (57)*  45.6/43.2 (192)*  55.0/53.7 (337)  64.7/62.9 (326)  74.2/75.2 (149)*  82.2/80.0 (15)*
  atajadas 3.5     12.8/9.1 (11)*  18.0/20.0 (40)*  25.4/23.0 (217)  34.8/39.9 (346)*  44.5/40.7 (290)*  54.2/58.0 (138)*  63.3/48.8 (41)*  73.5/0.0 (1)*
  atajadas 4.5     4.4/0.0 (6)*  8.3/6.9 (73)*  12.7/13.5 (171)*  17.7/19.3 (233)  24.8/25.8 (365)  34.2/38.1 (173)*  43.9/37.9 (58)*  52.8/40.0 (5)*
  gol_asis 0.5     7.7/7.1 (4265)  11.9/10.9 (3770)  16.7/17.4 (2740)  24.9/24.7 (2503)  33.9/39.9 (1319)*
  recibidas 0.5    27.9/26.3 (604)  35.4/34.4 (3387)  45.5/47.5 (4551)  54.5/57.6 (2806)*  64.8/65.4 (2056)  74.1/76.2 (1193)
  recibidas 1.5    8.3/7.1 (1926)  12.7/12.0 (4153)  18.8/18.6 (2806)  24.2/27.3 (3259)*  35.5/36.5 (1623)  44.8/51.4 (830)*
  recibidas 2.5    3.4/2.9 (6763)  7.2/8.0 (4871)  12.3/13.9 (1220)  17.0/18.9 (1103)  23.3/29.5 (640)*
  tarjeta 0.5      9.0/9.2 (2265)  12.9/12.3 (5352)  16.6/17.4 (5603)  22.5/22.7 (1377)

Con alineación (se sabe quién es titular)
  mercado           casos    Duela   Últ.5 Temporada Posición  dijo/pasó      estado
  goles 0.5         14597   0.2871  0.3322    0.3064   0.3033    9.8/  9.9%   ACTIVO
  goles 1.5         14597   0.0506  0.1206    0.0802   0.0546    0.9/  1.1%   ACTIVO
  asistencias 0.5   14597   0.2474  0.2904    0.2665   0.2556    7.1/  7.2%   ACTIVO
  tiros 0.5         14597   0.5835  0.6639    0.6336   0.6592   55.3/ 55.8%   ACTIVO
  tiros 1.5         14597   0.4818  0.5523    0.5278   0.5582   27.2/ 28.0%   ACTIVO
  tiros 2.5         14597   0.3137  0.3752    0.3479   0.3720   12.7/ 13.7%   ACTIVO
  tiros 3.5         14597   0.1817  0.2420    0.2099   0.2183    5.3/  6.3%   ACTIVO
  puerta 0.5        14597   0.5105  0.5725    0.5408   0.5518   26.4/ 26.8%   ACTIVO
  puerta 1.5        14597   0.2139  0.2672    0.2378   0.2358    6.5/  7.2%   ACTIVO
  faltas 0.5        14597   0.6392  0.7338    0.6906   0.6919   53.0/ 53.5%   ACTIVO
  faltas 1.5        14597   0.4792  0.5476    0.5200   0.5234   21.0/ 21.6%   ACTIVO
  faltas 2.5        14597   0.2380  0.2884    0.2635   0.2590    7.1/  7.2%   ACTIVO
  atajadas 1.5       1084   0.4973  0.5698    0.5330   0.5102   78.6/ 79.4%   ACTIVO
  atajadas 2.5       1084   0.6574  0.7451    0.6991   0.6822   58.0/ 57.0%   ACTIVO
  atajadas 3.5       1084   0.6412  0.7352    0.6972   0.6653   38.1/ 38.3%   ACTIVO
  atajadas 4.5       1084   0.5222  0.5938    0.5608   0.5426   22.6/ 23.7%   ACTIVO
  gol_asis 0.5      14597   0.3992  0.4490    0.4237   0.4227   15.8/ 16.0%   ACTIVO
  recibidas 0.5     14597   0.6246  0.7118    0.6778   0.6934   49.0/ 50.4%   ACTIVO
  recibidas 1.5     14597   0.4469  0.5162    0.4908   0.5104   20.1/ 21.0%   ACTIVO
  recibidas 2.5     14597   0.2364  0.2904    0.2642   0.2719    7.2/  7.9%   ACTIVO
  tarjeta 0.5       14597   0.4076  0.4606    0.4409   0.4165   14.6/ 14.8%   ACTIVO
Bandas de «más de»: dijo/pasó (casos). * = sin calibrar: no se muestra ese porcentaje.
  goles 0.5        3.5/3.1 (4621)  7.2/6.8 (5261)  12.1/12.2 (1851)  17.7/17.6 (890)  24.4/24.4 (1513)  30.0/40.1 (461)*
  goles 1.5        0.7/0.8 (14065)  5.3/8.1 (532)*
  asistencias 0.5  3.6/3.5 (5957)  7.8/7.8 (5361)  11.8/11.9 (2838)  15.1/19.5 (441)*
  tiros 0.5        17.1/14.0 (437)*  26.5/24.8 (860)  34.6/34.1 (1655)  45.3/43.3 (4291)  55.4/57.2 (2173)  65.7/69.3 (1122)*  76.3/78.9 (1935)  85.6/87.8 (1719)  90.4/96.3 (405)*
  tiros 1.5        2.8/2.0 (645)*  7.5/6.9 (1665)  12.2/11.5 (2907)  17.4/17.9 (2348)  24.2/25.0 (2047)  35.6/38.1 (1233)  46.0/46.1 (1149)  54.0/59.8 (1115)*  64.5/64.4 (1015)  72.0/79.9 (473)*
  tiros 2.5        2.6/2.2 (5501)  6.9/6.9 (3862)  12.8/16.1 (809)*  16.8/19.4 (929)  25.5/26.7 (1547)  35.0/39.3 (983)*  46.1/52.0 (966)*
  tiros 3.5        1.3/1.4 (10028)  7.2/8.5 (1686)  11.5/15.5 (1135)*  17.6/21.5 (587)*  25.4/29.2 (1161)*
  puerta 0.5       7.7/5.2 (1049)*  12.4/12.6 (2584)  18.6/17.4 (3829)  24.2/23.3 (2314)  35.7/37.1 (1824)  45.5/48.7 (1386)*  54.2/57.4 (1193)*  60.7/69.4 (418)*
  puerta 1.5       2.2/1.9 (9160)  7.5/8.3 (2054)  12.3/14.4 (1482)  17.4/20.3 (836)  24.4/29.9 (1065)*
  faltas 0.5       27.5/23.4 (1186)*  33.7/33.6 (2179)  46.8/47.1 (2114)  56.1/55.0 (3756)  65.0/67.4 (4281)  73.6/78.9 (1081)*
  faltas 1.5       3.8/3.5 (916)  7.4/7.0 (2119)  12.1/11.8 (1171)  18.0/18.1 (2948)  25.4/25.8 (4448)  33.7/36.0 (2371)  44.3/48.4 (624)*
  faltas 2.5       2.4/2.2 (5826)  7.3/7.5 (5048)  12.0/11.9 (2531)  17.6/18.6 (896)  20.5/25.7 (296)*
  atajadas 1.5     56.0/72.2 (18)*  66.1/67.9 (140)*  75.6/77.1 (415)  84.4/83.5 (456)  91.5/94.5 (55)*
  atajadas 2.5     27.6/37.5 (8)*  36.6/41.4 (58)*  45.5/41.6 (190)*  54.9/53.8 (338)  64.6/63.0 (327)  74.1/75.7 (148)*  82.1/80.0 (15)*
  atajadas 3.5     12.9/8.3 (12)*  18.1/19.1 (42)*  25.5/23.5 (217)  34.7/39.5 (349)*  44.5/41.0 (290)*  54.4/58.8 (136)*  63.4/48.6 (37)*  73.3/0.0 (1)*
  atajadas 4.5     4.3/0.0 (6)*  8.3/6.6 (76)*  12.7/13.9 (166)*  17.6/19.2 (240)  24.8/26.4 (367)  34.3/38.2 (170)*  43.9/35.2 (54)*  52.6/40.0 (5)*
  gol_asis 0.5     4.1/3.3 (886)*  7.9/7.3 (4555)  12.8/12.1 (3637)  17.2/18.6 (1552)  25.4/25.5 (2136)  34.8/38.1 (1831)*
  recibidas 0.5    17.4/18.1 (954)  25.1/26.1 (1468)  34.8/35.5 (2028)  45.5/45.4 (3107)  53.3/56.4 (2226)*  63.7/65.7 (2668)  74.4/75.9 (1833)  80.4/85.3 (313)*
  recibidas 1.5    3.5/3.3 (1864)  7.7/6.9 (2128)  13.1/12.0 (2358)  17.8/17.6 (1637)  24.1/26.1 (3396)  36.0/38.2 (2015)  44.0/48.3 (812)*  52.5/61.5 (387)*
  recibidas 2.5    2.0/1.8 (6920)  6.9/7.3 (3796)  12.3/14.2 (1801)  17.0/19.4 (1223)  26.0/30.1 (857)*
  tarjeta 0.5      7.9/7.3 (3082)  12.7/12.1 (3266)  16.7/17.5 (6728)  22.8/23.5 (1521)
Forma de goles       empirica  poisson 0.17036  binomial 0.17033  empirica 0.16987
Forma de asistencias empirica  poisson 0.24494  binomial 0.24477  empirica 0.24461
Forma de tiros       empirica  poisson 0.40739  binomial 0.40329  empirica 0.39974
Forma de puerta      empirica  poisson 0.37216  binomial 0.37121  empirica 0.36807
Forma de faltas      empirica  poisson 0.47076  binomial 0.46908  empirica 0.46557
Forma de atajadas    binomial  poisson 0.57761  binomial 0.57611  empirica 0.58130
Forma de gol_asis    empirica  poisson 0.40713  binomial 0.40680  empirica 0.40544
Forma de recibidas   empirica  poisson 0.45294  binomial 0.45063  empirica 0.44979
Forma de tarjeta     empirica  poisson 0.40509  binomial 0.40509  empirica 0.40321
Líneas fijas de prueba, sin momios: no se mide ventaja. Todo es práctica.
```
