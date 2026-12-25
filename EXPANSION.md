# Agregar NFL, NHL y soccer

## Se reutiliza
`core/` (descargas, publicación, verificación), la forma de publicar, el registro inmutable y la compuerta
(sports/nba/ventaja.py, habrá que separar lo que es solo de la NBA) y el diseño de la página.

## Se hace nuevo por deporte, en sports/<deporte>/
Datos, modelo, pruebas y su propia calibración. Nada de la NBA se copia como si ya estuviera probado.

## Orden para cada deporte
1. **Primero juntar líneas y resultados** (lo único que se pierde si no se guarda a tiempo).
2. Cargar historial. 3. Modelo de equipo y prueba contra referencias simples (local, Elo).
4. Jugadores y lesiones. 5. Página. 6. Medir ventaja.

## NFL
- Fuente probable: la de ESPN (`.../sports/football/nfl/scoreboard`); hay que verificarla.
- Un partido por semana por equipo: muestras chicas, la compuerta de 200 casos tarda cerca de una temporada.
- Lo que más pesa: quarterback titular, lesiones, descanso, clima y localía.
- Mercados: spread, total, ganador; números clave como 3 y 7.

## NHL
Portero titular confirmado, marcadores bajos (mejor un modelo de goles tipo Poisson), prórroga y penales.

## Soccer
Tres resultados (local, empate, visita), goles tipo Poisson, rotaciones y cada liga por separado.

## Regla
No tocar lo de la NBA al agregar otro deporte: Probar.cmd debe seguir en OK.
