# Plan Soccer de Duela (26 dic 2026)

## Qué se quiere
- Ligas (11): Liga MX, Argentina, Premier League, Championship, LaLiga, Serie A, Bundesliga, Ligue 1, Eredivisie,
  Primeira Liga y Pro League de Bélgica. Champions League al final.
- PRIORIDAD del usuario: ser lo más certero posible en TIROS DE ESQUINA (totales y por equipo) y en GOLES
  (totales y por equipo). Lo demás va después.
- Partido: ganador a 3 vías, doble oportunidad, empate no apuesta, hándicap, goles totales, goles por equipo,
  ambos anotan.
- Lo mismo por mitad (1ª y 2ª) donde los datos alcancen.
- Equipo: tiros de esquina (prioridad) y tarjetas (total y por equipo).
- Jugadores: anotador, asistencias, gol o asistencia, tiros, tiros a puerta, faltas cometidas y recibidas,
  tarjeta, atajadas del portero.
- Todo se califica a 90 minutos más reposición. Prórroga y penales NO cuentan (liguilla, Champions).

## Análisis y contexto (pedido del usuario; aplica a S2, S3 y S5)
- Cada liga se ajusta por separado. Liga MX cambia mucho entre torneos: probar cuánto pesa lo reciente y cuánto
  la historia, con frenos para torneos cortos.
- Cruzar datos: ataque de un equipo contra defensa del rival, local o visitante, tiros con goles y esquinas.
- Contexto a probar: días de descanso y partidos entre semana, bajas y alineaciones, cambio de técnico, altitud,
  liguilla o eliminatoria, ida y vuelta, clásicos, equipos que ya no juegan por nada, ascendidos, árbitro.
- Un factor entra al número solo si hay datos y mejora el examen. Si no, se muestra como nota junto al partido,
  sin mover la probabilidad.

## Datos (revisado el 26 dic 2026 desde GitHub, gratis)
| Fuente | Trae | Límites |
|---|---|---|
| raw.githubusercontent.com/oladeeayo/open-matchday/master/data/<liga>/ | temporada actual, se actualiza diario: results_2627.csv (marcador, tiros, esquinas, tarjetas), players_2627.csv (minutos, goles, asistencias, tiros, faltas, tarjetas, atajadas), goals_2627.csv | Solo temporada actual. Liga MX: jul-dic 2026 y SIN marcador al descanso. Uso no comercial y con crédito (ver su DISCLAIMER). Proyecto de una sola persona |
| raw.githubusercontent.com/xgabora/Club-Football-Match-Data/main/data/Matches.csv (45 MB) | Europa 2000 a sep 2026 (códigos E0, E1, SP1, I1, D1, F1, N1, P1, B1) con descanso y momios; MEX y ARG 2012 a dic 2024 | MEX y ARG sin descanso, esquinas ni tiros, y con día y mes volteados (historial.py lo corrige). Esquinas de N1, P1 y B1 solo desde 2017. Actualización ocasional |
| raw.githubusercontent.com/openfootball/football.json/master/<temporada>/<liga>.json | marcador final y al descanso; mx.1 2024-25 | No hay mx.1 de 2025-26 ni 2026-27 |

- Carpetas de open-matchday (todas revisadas): MEX_1_liga-mx, ARG_1_liga-profesional, ENG_1_premier-league,
  ENG_2_championship, ESP_1_la-liga, ITA_1_serie-a, GER_1_bundesliga, FRA_1_ligue-1, NED_1_eredivisie,
  POR_1_primeira-liga, BEL_1_pro-league. Las 11 traen esquinas en la temporada actual y goles de jugador que
  cuadran con el marcador. Liga MX y Argentina NO traen marcador al descanso. Las esquinas por mitad casi nunca vienen.
- OJO: goals_2627.csv viene incompleto (solo 88 de 160 y 100 de 167 partidos con todos sus goles). NO sacar de ahí
  el marcador al descanso.
- Sin probar (desde donde se programa están bloqueados; probar en la computadora del usuario): ESPN (calendario,
  líneas, alineaciones, marcador por mitad, jugadores de temporadas pasadas) y
  football-data.co.uk (new/MEX.csv: momios de Liga MX).
- Huecos, a llenar con ESPN: ESQUINAS de temporadas pasadas de Liga MX y Argentina (solo hay 2026: 167 y 510
  partidos), descanso de ambas y temporadas pasadas de jugadores.
- No hay historial de líneas ni momios de ESQUINAS: no se puede medir contra el mercado hacia atrás.

## Reglas
1. Leer AGENTS.md, REGLAS_HEREDADAS.md, PROGRESO.md y este plan.
2. Una fase por sesión. Al terminar: marcar HECHA aquí, anotar en PROGRESO.md y detenerse.
3. Solo biblioteca estándar. Código en sports/soccer/, pruebas en sports/soccer/tests/, página en docs/soccer.js y
   docs/soccer.json, bases en datos/soccer*.sqlite. No tocar NBA, NFL ni NHL salvo lo mínimo; si soccer falla,
   ellas siguen. Imitar la estructura de sports/nhl/.
4. Sin líneas ni momios inventados, sin nombres de casas, momios del usuario solo en su navegador.
5. Ajuste con temporadas hasta 2022-23, examen con 2023-24 a 2025-26; 2026-27 es la prueba con partidos nuevos.
   Si una liga no tiene datos para eso, decirlo en la página.
6. Lo que no gane a una referencia simple no se activa. Todo dice "práctica". No prometer ganancias.
7. Fotos de pronósticos antes del partido, sin poder modificarse.
8. Un nombre de equipo por club: tabla de equivalencias entre fuentes, con prueba de que no queden sin emparejar.

## Fases

### S1. Datos y guardado de líneas. Estado: HECHA (revisada y corregida el 26 dic; falta confirmar en la compu del
### usuario que ESPN ya responde y guarda líneas, ver PROGRESO.md)
- Cargar_SOCCER.cmd: historial de las 11 ligas en datos/soccer_historial.sqlite (partidos y jugadores); correr dos
  veces no duplica.
- Guardar antes de cada partido líneas y momios publicados, alineaciones y bajas (ESPN). Lo llama Actualizar.cmd.
  Va primero: lo que no se guarda hoy no se recupera.
- El programa dice en pantalla cuántos partidos, líneas y alineaciones encontró por liga (líneas que empiezan
  con SOCCER), y si football-data respondió.
- Listo cuando: marcadores cuadran entre fuentes y el usuario manda sus líneas SOCCER.

### S2. Modelo de goles. Estado: HECHA (cerrada el 27 dic; ver sports/soccer/INFORME_MODELO.md)
- Goles esperados por equipo: ataque, defensa (goles y tiros a puerta), localía por liga, descanso, ascendidos.
  Poisson con corrección de marcadores bajos (Dixon-Coles).
- Mercados: total 1.5, 2.5, 3.5, 4.5 y por equipo 0.5, 1.5, 2.5.
- Examen por liga contra: promedio de liga, promedio del equipo, Elo y momios históricos (solo como vara: se
  espera que los momios ganen; reportarlo así).

### S3. Modelo de esquinas. Estado: HECHA (27 dic; examen completo en la compu del
### usuario: 58 de 121 mercados activos, ver sports/soccer/INFORME_ESQUINAS.md). Pendiente: Liga MX se queda corta.
- Modelo propio (no salido de los goles): esquinas que saca y que concede cada equipo, local o visitante, rival,
  tiros. Probar Poisson contra binomial negativa; el total puede no ser la suma de dos conteos independientes.
- Mercados: total 7.5 a 12.5, por equipo 2.5 a 6.5 y cualquier línea que escriba el usuario.
- Probar varias ventanas y frenos (equipos con pocos partidos se acercan al promedio de liga).
- Examen por liga contra promedio de liga y promedio del equipo. Calibración por línea ("dijo X% / pasó Y%").
  Las esquinas varían mucho entre partidos: si la mejora es pequeña, decirlo.
- Liga MX y Argentina: activar solo si hay historial suficiente; si no, rotular "pocos datos".

### S4. Resto de mercados. Estado: HECHA (27 dic). Champions no: no hay forma honesta de comparar ligas.
- 3 vías, doble oportunidad, empate no apuesta, hándicap (con devolución), ambos anotan.
- Mitades con su propia parte (donde haya marcador al descanso). Tarjetas con su propio conteo.
- Champions: solo si hay forma honesta de comparar ligas.

### S5. Pestaña Soccer en la página. Estado: HECHA con goles y esquinas (27 dic, adelantada a S4).
### Mitades y Tarjetas se agregaron en S4; Jugadores en S6.
- Activar el botón "Soccer pronto". Selector de liga; secciones Partido, Esquinas, Jugadores, Mitades,
  Rendimiento. Goles y esquinas primero. Revisar mi línea (también de esquinas).
- Crédito a las fuentes al pie. Se ve bien en celular. La tira muestra el partido elegido.

### S6. Proyecciones de jugador. Estado: HECHA (27 dic). Solo hay temporada 2026-27: ajuste antes de noviembre, examen después.
- Minutos esperados (titular o suplente) por la producción por minuto, ajustada por rival. Sin alineación
  confirmada, decirlo. Solo se activa lo que gane al promedio reciente.

### S7. Probabilidades de jugador. Estado: HECHA (27 dic; ver sports/soccer/INFORME_PROBABILIDADES_JUGADORES.md)
- Distribución por estadística y calibración. Con pocos partidos por jugador, casi todo saldrá "sin calibrar":
  no forzarlo.

### S8. Candidatos en la página. Estado: HECHA (27 dic; falta calificar los candidatos ya guardados)
- Como NHL H7: candidatos (primero esquinas y goles), anotadores, revisar mi línea.

### S9. Calificar, aprender y medir. Estado: HECHA (27 dic, adelantada a S6-S8). Sin líneas de esquinas ni tarjetas: ahí no se mide ventaja.
- Como sports/nhl/ventaja.py. Ventaja solo si se demuestra contra líneas guardadas.
