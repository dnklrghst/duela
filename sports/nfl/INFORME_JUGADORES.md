# NFL picks P2: proyecciones de jugador

Elegido con 2017-2022; examen 2023-2025. Referencia: el promedio reciente del propio jugador.
Se supone que se sabe quién estará disponible y quién es el QB titular. No se usan líneas de casas.
Que gane al promedio no significa que gane a una casa.

| Mercado | Casos | Falla el modelo | Falla el promedio | Sesgo | ¿Quién gana? |
|---|---|---|---|---|---|
| Pases intentados | 1549 | 6.63 | 7.49 | +0.37 | **modelo** |
| Pases completos | 1549 | 4.66 | 5.26 | +0.18 | **modelo** |
| Yardas de pase | 1549 | 59.14 | 64.41 | +0.79 | **modelo** |
| TD de pase | 1549 | 0.91 | 0.93 | -0.00 | **modelo** |
| Intercepciones | 1549 | 0.69 | 0.70 | +0.00 | **modelo** |
| Acarreos | 3083 | 3.89 | 4.22 | -0.00 | **modelo** |
| Yardas por carrera | 3083 | 23.40 | 25.22 | +0.85 | **modelo** |
| Recepciones | 7159 | 1.68 | 1.75 | -0.00 | **modelo** |
| Yardas por recepción | 7159 | 23.39 | 24.10 | +0.17 | **modelo** |
| Carrera + recepción | 9120 | 25.77 | 26.95 | +0.52 | **modelo** |
| Anota TD (Brier) | 9120 | 0.1913 | 0.1979 | -1.2 puntos | **modelo** |

- «Falla» = error medio en las unidades del mercado; en TD, error de la probabilidad (menos es mejor).
- Quién gana se decide con el error al cuadrado y un intervalo del 95% por semanas.
- Donde no gana el modelo, se usará el promedio y se dirá.
- Sesgo positivo: el modelo proyecta de más.

## ¿Sale lo que dice? (2023-2025)

Cada casilla: lo que Duela dijo en promedio → lo que pasó (casos). ✓ = diferencia menor a 3 puntos con
200 casos o más. Las líneas de prueba salen de la mediana reciente del jugador, no de una casa.

| Mercado | 50-59% | 60-69% | 70-79% | 80-89% | 90-99% |
|---|---|---|---|---|---|
| Pases intentados | 55→54 ✓ (769) | 65→61 (616) | 75→76 ✓ (630) | 86→87 ✓ (1429) | 94→94 ✓ (1196) |
| Pases completos | 55→53 ✓ (781) | 65→62 (633) | 76→78 ✓ (828) | 85→86 ✓ (1486) | 94→92 ✓ (900) |
| Yardas de pase | 55→47 (762) | 64→63 ✓ (745) | 75→77 ✓ (1044) | 84→83 ✓ (1365) | 94→93 ✓ (729) |
| TD de pase | 55→54 ✓ (848) | 65→63 ✓ (696) | 75→74 ✓ (917) | 83→82 ✓ (232) | 92→78 (9) |
| Intercepciones | 54→53 ✓ (1338) | 63→62 ✓ (200) | 77→81 (147) | 84→88 (306) | 90→100 (3) |
| Acarreos | 55→55 ✓ (2200) | 65→64 ✓ (2307) | 75→76 ✓ (2367) | 84→83 ✓ (1660) | 94→92 ✓ (676) |
| Yardas por carrera | 55→56 ✓ (3153) | 64→64 ✓ (2955) | 74→74 ✓ (1930) | 84→84 ✓ (1000) | 93→93 ✓ (208) |
| Recepciones | 55→55 ✓ (5579) | 65→64 ✓ (5627) | 75→74 ✓ (4325) | 84→82 ✓ (2317) | 93→93 ✓ (471) |
| Yardas por recepción | 55→55 ✓ (8555) | 64→64 ✓ (7205) | 74→72 ✓ (4278) | 83→81 ✓ (1279) | 92→93 (129) |
| Carrera + recepción | 55→55 ✓ (10037) | 64→64 ✓ (9060) | 74→74 ✓ (5723) | 84→82 ✓ (2194) | 92→93 ✓ (327) |

**Anota TD:** 8→11 (169); 16→17 ✓ (2411); 25→26 ✓ (3216); 34→36 ✓ (2166); 44→47 ✓ (912); 54→58 (216); 63→86 (28); 72→0 (2)

**Anota 2+ TD:** 4→4 ✓ (7970); 13→13 ✓ (1075); 23→32 (69); 33→50 (6)

Lo que no tiene ✓ se mostrará como «sin calibrar».
