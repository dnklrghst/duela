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
