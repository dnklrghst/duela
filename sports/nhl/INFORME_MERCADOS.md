# NHL H3: mercados de partido y periodos (26 dic 2026)

Correcciones elegidas con 2016-17 a 2022-23. Examen con 2023-24 a 2025-26; aparte, 2026-27. Para repetirlo:
Modelo_NHL.cmd.

## Qué salió
- Poisson solo no sirve: da 16% de empates a los 60 min y pasa 22%; 30% de diferencias de 1 gol y pasa 18%.
  Corregido por diferencia de goles queda 22% y 19%.
- 26 de 40 mercados se activan (le ganan a la frecuencia de la liga con intervalo del 90% y están calibrados).
- Apagados: total del partido (5.5 y 6.5), casi todos los totales por periodo y varios del 1er periodo.
- En 2026-27 (600 partidos), de los 26 activos, p2_local_1.5 y p3_visita_1.5 no le ganan a la liga, y tres_vias,
  puck_local_-1.5, visita_2.5 y p3_visita_0.5 salen "sin calibrar". Vigilarlos; no se cambió nada por eso.

## Límites
- Con 40 mercados, alguno puede pasar la prueba por suerte.
- La lista de activos se eligió con el examen 2023-2026: sus cifras ahí son algo optimistas.
- Puck line, total y goles por equipo del partido incluyen prórroga y penales. Tres vías y periodos, no.
- El ganador sale del Elo: cambiar de portero no mueve el moneyline, y casi no mueve lo demás.
- Sin líneas históricas: no hay ninguna ventaja demostrada contra el mercado.

## Tabla completa
```
Diferencia de goles a los 60 minutos (%)   0 (empate)      1      2      3     4+
  Pasó                                     22.1   17.9   20.0   23.3   16.7
  Poisson solo                             16.2   29.6   22.9   15.1   16.1
  Corregida                                22.0   19.1   19.9   22.9   16.1
Error en el marcador exacto (menos es mejor): Poisson solo 3.8471, Corregida 3.7900
Mejora que se conserva de H2 (intervalo del 90%; positivo = sigue ganando):
  goles por equipo vs liga         entre +0.0522 y +0.0971
  diferencia vs liga               entre +0.2314 y +0.4055
  goles por equipo vs equipo       entre +0.0029 y +0.0225
  diferencia vs equipo             entre +0.0119 y +0.0911
  diferencia vs Elo                entre +0.0051 y +0.0307

Examen 2023-24 a 2025-26: 4192 partidos. Dijo/pasó = primera opción (local, o 'sí/más de').
Mercado                dijo / pasó  error mod/liga  por tramos: dijo>pasó (200+ casos)
moneyline             53.9 /  54.1  0.6729/0.6903  36>37 45>49 55>53 64>64 74>74 ACTIVO
tres_vias             42.5 /  42.4  1.0468/1.0657  18>20 23>23 35>36 44>43 54>52 64>62 ACTIVO
puck_local_-1.5       32.6 /  32.9  0.6193/0.6333  17>19 26>27 35>34 44>42 ACTIVO
puck_visita_-1.5      26.2 /  27.1  0.5723/0.5850  16>19 25>26 34>33 44>44 ACTIVO
total_5.5             55.4 /  56.1  0.6864/0.6861  48>59 55>55 62>61 (sin calibrar) no
total_6.5             45.1 /  44.8  0.6880/0.6882  39>43 45>44 52>49 no
local_2.5             62.8 /  62.4  0.6497/0.6626  47>46 56>55 65>65 74>72 ACTIVO
visita_2.5            57.2 /  58.3  0.6690/0.6797  46>47 55>58 64>63 73>73 ACTIVO
local_3.5             41.6 /  40.6  0.6659/0.6759  27>27 36>35 44>44 54>49 ACTIVO
visita_3.5            36.1 /  37.0  0.6511/0.6591  26>28 35>38 44>42 ACTIVO
p1_tres_vias          35.3 /  34.4  1.0951/1.0989  27>28 34>34 43>38 (sin calibrar) no
p1_puck_local_-1.5    12.7 /  12.4  0.3726/0.3744  9>10 14>13 no
p1_puck_visita_-1.5   10.6 /  10.8  0.3384/0.3418  8>9 13>12 ACTIVO
p1_total_0.5          82.9 /  82.6  0.4628/0.4632  83>83 no
p1_total_1.5          52.6 /  53.5  0.6906/0.6914  49>51 53>54 no
p1_total_2.5          25.9 /  25.7  0.5685/0.5699  26>25 ACTIVO
p1_local_0.5          59.9 /  60.0  0.6716/0.6738  57>57 63>63 ACTIVO
p1_visita_0.5         57.1 /  57.4  0.6812/0.6824  48>51 56>56 63>62 no
p1_local_1.5          23.4 /  22.7  0.5344/0.5365  18>21 24>23 no
p1_visita_1.5         20.9 /  21.1  0.5111/0.5151  18>18 23>23 ACTIVO
p2_tres_vias          37.5 /  37.3  1.0870/1.0948  28>28 34>34 43>43 ACTIVO
p2_puck_local_-1.5    15.5 /  15.6  0.4295/0.4334  9>10 15>15 22>22 ACTIVO
p2_puck_visita_-1.5   12.6 /  12.6  0.3754/0.3792  9>8 13>14 ACTIVO
p2_total_0.5          87.4 /  88.8  0.3511/0.3504  87>89 no
p2_total_1.5          61.5 /  62.1  0.6632/0.6642  59>59 63>63 no
p2_total_2.5          34.4 /  32.9  0.6335/0.6340  34>33 no
p2_local_0.5          65.8 /  66.7  0.6332/0.6363  58>62 65>66 72>72 ACTIVO
p2_visita_0.5         62.5 /  63.1  0.6556/0.6592  57>58 64>65 ACTIVO
p2_local_1.5          29.6 /  29.0  0.6003/0.6033  27>27 33>32 ACTIVO
p2_visita_1.5         26.2 /  25.4  0.5628/0.5665  18>18 25>25 33>30 ACTIVO
p3_tres_vias          38.6 /  38.7  1.0783/1.0874  27>26 35>36 43>42 ACTIVO
p3_puck_local_-1.5    16.9 /  16.4  0.4412/0.4464  16>15 22>21 ACTIVO
p3_puck_visita_-1.5   14.5 /  15.5  0.4275/0.4318  9>9 14>16 22>23 ACTIVO
p3_total_0.5          88.8 /  89.5  0.3365/0.3355  89>90 90>90 no
p3_total_1.5          63.1 /  64.8  0.6502/0.6487  59>68 63>65 (sin calibrar) no
p3_total_2.5          35.7 /  36.4  0.6573/0.6562  36>36 no
p3_local_0.5          65.8 /  66.1  0.6368/0.6405  58>59 66>66 72>72 ACTIVO
p3_visita_0.5         63.2 /  64.4  0.6485/0.6510  57>59 64>66 71>69 ACTIVO
p3_local_1.5          30.6 /  30.3  0.6079/0.6135  27>27 34>33 ACTIVO
p3_visita_1.5         27.8 /  28.0  0.5906/0.5937  26>27 33>32 ACTIVO

Partidos nuevos 2026-27: 600 partidos. Dijo/pasó = primera opción (local, o 'sí/más de').
Mercado                dijo / pasó  error mod/liga  por tramos: dijo>pasó (200+ casos)
moneyline             54.2 /  52.0  0.6699/0.6925  55>54
tres_vias             43.0 /  39.5  1.0447/1.0733  23>24 35>34 44>44 (sin calibrar)
puck_local_-1.5       32.8 /  29.5  0.5873/0.6068  26>24 35>28 (sin calibrar)
puck_visita_-1.5      26.2 /  28.2  0.5672/0.5949  25>26
total_5.5             56.5 /  59.0  0.6771/0.6775  56>58
total_6.5             46.3 /  48.3  0.6949/0.6934  45>49
local_2.5             63.6 /  61.8  0.6510/0.6651  65>60
visita_2.5            57.9 /  60.8  0.6546/0.6697  56>57 64>71 (sin calibrar)
local_3.5             42.4 /  41.2  0.6696/0.6777  36>39 45>41
visita_3.5            36.8 /  38.8  0.6477/0.6686  35>38
p1_tres_vias          35.5 /  35.0  1.0887/1.0994  27>26 34>34
p1_puck_local_-1.5    12.8 /  14.5  0.4073/0.4162  13>15
p1_puck_visita_-1.5   10.6 /  11.3  0.3466/0.3540  8>6 12>16
p1_total_0.5          83.1 /  85.2  0.4219/0.4224  83>85
p1_total_1.5          53.0 /  59.0  0.6825/0.6805  53>60 (sin calibrar)
p1_total_2.5          26.2 /  28.0  0.5920/0.5937  26>28
p1_local_0.5          60.4 /  61.7  0.6570/0.6668  57>54 63>68
p1_visita_0.5         57.2 /  61.8  0.6645/0.6667  56>61 (sin calibrar)
p1_local_1.5          23.7 /  27.2  0.5871/0.5896  24>27 (sin calibrar)
p1_visita_1.5         21.0 /  21.7  0.5155/0.5229  18>16 23>25
p2_tres_vias          37.9 /  37.5  1.0802/1.0932  28>27 34>34 43>47
p2_puck_local_-1.5    15.8 /  16.5  0.4448/0.4489  15>16
p2_puck_visita_-1.5   12.4 /  15.3  0.4211/0.4294  13>16
p2_total_0.5          87.6 /  88.8  0.3520/0.3506  88>89
p2_total_1.5          61.9 /  64.7  0.6536/0.6502  63>64
p2_total_2.5          34.8 /  36.0  0.6572/0.6554  35>36
p2_local_0.5          66.4 /  65.8  0.6391/0.6426  66>65
p2_visita_0.5         62.5 /  64.8  0.6409/0.6488  64>67
p2_local_1.5          30.1 /  29.7  0.6109/0.6083  27>29 33>31
p2_visita_1.5         26.2 /  27.0  0.5733/0.5840  25>25
p3_tres_vias          38.1 /  38.0  1.0707/1.0808  27>25 35>37 43>44
p3_puck_local_-1.5    16.7 /  15.3  0.4199/0.4286  16>14
p3_puck_visita_-1.5   15.1 /  15.3  0.4270/0.4288  15>15
p3_total_0.5          89.3 /  92.0  0.2834/0.2812  89>92
p3_total_1.5          64.3 /  64.3  0.6491/0.6518  64>64
p3_total_2.5          36.9 /  35.8  0.6502/0.6532  36>34
p3_local_0.5          66.2 /  65.8  0.6353/0.6427  66>64
p3_visita_0.5         64.5 /  68.2  0.6200/0.6259  65>68 (sin calibrar)
p3_local_1.5          31.0 /  29.8  0.6028/0.6100  27>25 34>33
p3_visita_1.5         29.1 /  27.8  0.5918/0.5917  27>25 33>31

Sin líneas históricas: nada de esto demuestra ventaja contra el mercado. Todo es práctica.
```
