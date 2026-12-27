# Plan NHL de Duela (26 dic 2026)

## Qué se quiere
- Partido: moneyline (con prórroga y en tiempo regular a tres vías), puck line, goles totales y por equipo.
- Los mismos mercados en cada periodo (1º, 2º, 3º), incluido empate del periodo.
- Jugadores: tiros a puerta, goles (anotador), asistencias, puntos, tiros bloqueados, hits y atajadas del portero.
  Puntos en power play si los datos alcanzan.

## Datos (comprobado el 26 dic 2026 desde GitHub, gratis)
Base: https://github.com/sportsdataverse/sportsdataverse-data/releases/download/<etiqueta>/<archivo>_AAAA.csv
(AAAA es el año en que TERMINA la temporada: 2027 = 2026-27).

| Etiqueta / archivo | Trae |
|---|---|
| nhl_schedules / nhl_schedule | calendario, partidos futuros y marcadores |
| nhl_skater_boxscores / skater_box | goles, asistencias, puntos, tiros, hits, bloqueos, minutos (toi), goles en PP |
| nhl_goalie_boxscores / goalie_box | titular, tiros recibidos, atajadas, goles |
| nhl_team_boxscores / team_box | totales por equipo |
| nhl_scoring / scoring | cada gol con periodo y fuerza |
| nhl_shots_by_period / shots_by_period | tiros por periodo |
| nhl_pbp_lite / play_by_play_lite | jugada por jugada con xg (unos 260 MB por temporada: solo si hace falta) |

- Vistos: temporada 2011 (box y goles) y 2027 (600 partidos jugados, hasta el 22 dic). Revisar los años de en medio
  al cargar. Puede haber varios días de atraso.
- NO hay historial de líneas ni momios. NO se comprobó dónde sacar antes del partido el portero titular ni las
  bajas: probar ESPN o la API de la NHL en la computadora del usuario (desde donde se programa están bloqueadas).

## Reglas
1. Leer AGENTS.md, REGLAS_HEREDADAS.md, PROGRESO.md y este plan.
2. Una fase por sesión. Al terminar: marcar HECHA aquí, anotar en PROGRESO.md y detenerse.
3. Solo biblioteca estándar. Código en sports/nhl/, pruebas en sports/nhl/tests/, página en docs/nhl.js y
   docs/nhl.json, bases en datos/nhl*.sqlite. No tocar NBA ni NFL salvo lo mínimo; si NHL falla, ellas siguen.
4. Sin líneas ni momios inventados, sin nombres de casas, momios del usuario solo en su navegador.
5. Ajuste con temporadas 2017-2023, examen con 2024-2026; 2027 es la prueba con partidos nuevos.
6. Lo que no gane a una referencia simple no se activa. Todo dice "práctica". No prometer ganancias.
7. Fotos de pronósticos antes del partido, sin poder modificarse.

## Fases

### H1. Datos y guardado de líneas. Estado: HECHA (26 dic 2026)
- Cargar_NHL.cmd: historial 2011 a hoy en datos/nhl_historial.sqlite; correr dos veces no duplica.
- Guardar líneas y momios publicados antes de cada partido (como sports/nfl/recolector.py). Va primero porque lo
  que no se guarda hoy no se recupera. Lo llama Actualizar.cmd.
- Listo cuando: marcadores y goles por periodo cuadran; el usuario confirma que las líneas llegan en su compu.

- Hecho: sports/nhl/historial.py (Cargar_NHL.cmd) y recolector.py (lo llama Actualizar.cmd). Carga real 2011-2027:
  los goles por periodo cuadran con el marcador. Equipos mudados usan una clave: ATL=WPG, PHX y ARI=UTA.
- En las bases: partidos, periodos, patinadores, porteros (nhl_historial.sqlite); partidos, lineas, previas (nhl.sqlite,
  con portero probable y lesionados si ESPN los manda).
- Probado en la compu del usuario (26 dic): 36 partidos próximos, 18 con línea, 36 con portero probable, lesionados
  66 equipo-partido.
- 26 dic: el usuario da por buena la revisión de líneas y momios guardados en su compu (no revisada desde aquí).

### H2. Modelo de partido. Estado: HECHA (26 dic 2026)
- Goles esperados por equipo: ataque y defensa (goles y tiros), localía, partidos seguidos, portero.
- Manejar aparte prórroga, penales y portería vacía.
- Examen contra: promedio de liga, promedio del equipo y Elo.

- Hecho: sports/nhl/modelo.py, evaluar.py, parametros.json, INFORME_MODELO.md y Modelo_NHL.cmd. historial.py ahora
  guarda los goles a portería vacía (tabla vacias).
- Examen 2024-2026: el modelo se usa para goles por equipo y diferencia. Total: promedio del equipo. Ganador: Elo.
- Para H3: respetar "usar" de parametros.json (total y ganador NO salen del modelo); hay que hacer que las
  probabilidades por marcador cuadren con eso. proyectar() ya separa base, portería vacía, 60 minutos y final.
- Para H4: sin portero confirmado, pasar None (supone el habitual). Faltan las bajas de jugadores.
- Probado: descarga real 2011-2027, examen y pruebas. NO probado en Windows.

### H3. Mercados de partido y periodos. Estado: HECHA (26 dic 2026)
- De los goles esperados a la probabilidad de cada marcador (probar Poisson contra la distribución real,
  sobre todo empates y diferencias de 1 y 2 goles).
- Cada periodo con su propia parte; los tres suman el tiempo regular.
- Calibración por mercado: "dijo X% / pasó Y%".

- Hecho: sports/nhl/mercados.py, examen_mercados.py, parametros_mercados.json e INFORME_MERCADOS.md. Modelo_NHL.cmd
  corre los dos exámenes. 26 de 40 mercados activos.
- Para H4: usar mercados.pronosticar() (claves de equipo del historial: TBL, LAK, NJD, SJS, UTA). Mostrar apagados
  los mercados con activo=False. pronosticar() recalcula todo en cada llamada (cerca de 1 s): para muchos partidos,
  calcular entradas() una sola vez. Líneas distintas a las probadas no tienen calibración: rotularlas.
- Probado: descarga real, examen y pruebas. NO probado en Windows.

### H4. Pestaña NHL en la página. Estado: HECHA (26 dic 2026)
- Misma estética y menú con iconos: Partido, Jugadores, Periodos, Rendimiento. Elegir portero a mano si no hay dato.
- Momio justo y revisar un momio propio.

- Hecho: sports/nhl/pagina.py (escribe docs/nhl.json; lo llama Actualizar.cmd), docs/nhl.js y tests/test_pagina.py.
  Cambios pequeños en docs/index.html, core/publicar.py y config.json (apartado "nhl").
- Guarda fotos del pronóstico antes del partido (tabla fotos en datos/nhl.sqlite, no se pueden cambiar).
- Portero: se usa solo si ESPN lo marca confirmado; si no, el habitual. En este modelo pesa centésimas de gol.
- Solo las líneas de H3 (puck line 1.5, total 5.5/6.5, equipo 2.5/3.5 y las de periodo). Otras líneas: no.
- Para H5: la sección Jugadores solo muestra porteros y lesionados. Las bajas todavía no cambian nada.
- Para H8: fotos tiene p (porteros elegidos), p_base (habituales) y la línea; falta calificarlas.
- Probado: historial real 2011-2027, calendario real con líneas, porteros y bajas INVENTADOS, navegador a 360, 390
  y 895 px; NBA y NFL se ven igual (salvo el botón NHL). NO probado: Windows, ESPN en vivo, celular ni página publicada.

### H5. Proyecciones de jugador. Estado: HECHA (26 dic 2026)
- Minutos (toi) esperados x producción por minuto, contra el rival; power play aparte.
- Hits y bloqueos: medir si cambian según la arena donde se anotan.
- Atajadas: tiros esperados del rival x porcentaje de atajadas.
- Comparar con el promedio reciente del jugador.

- Hecho: sports/nhl/proyecciones.py, evaluar_jugadores.py, parametros_jugadores.json, INFORME_JUGADORES.md y
  tests/test_jugadores.py. Modelo_NHL.cmd corre también este examen.
- Las 8 proyecciones le ganan en 2023-2026 al promedio de 10 y de 82 partidos. Arena y power play: apagados.
- Puntos en power play: no se pueden con esta fuente.
- Para H6: usar proyecciones.cargar(), estado_actual() y de_equipo(); atajadas(estado.portero(...)). Hay que sacar
  al que no juega (parametro "fuera", con ids): falta emparejar los nombres de lesionados de ESPN, como se hace con
  los porteros en pagina.py. Vigilar hits contra el promedio de 82.
- Probado: descarga real 2011-2027, ajuste, examen y pruebas. NO probado en Windows.

### H6. Probabilidades de jugador. Estado: HECHA (26 dic 2026)
- Elegir distribución por estadística según calibración (Poisson, binomial negativa o empírica).

- Hecho: sports/nhl/probabilidad_jugadores.py, parametros_probabilidades.json, INFORME_PROBABILIDADES.md y
  tests/test_probabilidades.py. Modelo_NHL.cmd corre también este examen.
- Poisson: goles y puntos. Binomial negativa: tiros, asistencias, bloqueos, hits. Empírica: atajadas. 20 de 20
  mercados activos en el examen 2024-2026.
- Para H7: usar de_equipo() y de_portero() de probabilidad_jugadores.py (ya quitan lesionados con ids_fuera y marcan
  "duda"). Mostrar los nombres "confusos". Picks solo en bandas con calibrado=true (parametros "bandas"; la banda es
  la del lado más probable). Líneas distintas a las probadas no tienen calibración: rotularlas. El portero sale
  solo si se sabe cuál abre.
- Probado: descarga real 2011-2027, ajuste, examen y pruebas. NO probado en Windows ni el emparejado con nombres
  reales de lesionados de ESPN.

### H7. Picks de jugador en la página. Estado: HECHA (26 dic 2026)
- Alta probabilidad, diferencias contra su promedio, anotadores y revisar mi línea. Quitar bajas conocidas.

- Hecho: sports/nhl/picks.py (lo usa pagina.py), sección Jugadores en docs/nhl.js y tests/test_picks.py.
- Sin líneas reales: se llaman "candidatos" (70-92%, solo bandas calibradas, máximo 2 por jugador y 3 por
  estadística), con "paga bien desde". Atajadas solo con portero confirmado. "Día a día" no es candidato.
- Para H8: tabla fotos_jugadores en datos/nhl.sqlite (candidatos y proyección de todos; no se puede cambiar).
  Calificar la última foto antes del partido; quien no jugó no cuenta.
- Probado: pruebas, historial real 2011-2027 con partidos, líneas y lesionados INVENTADOS, navegador a 390 px. NO
  probado: Windows, ESPN en vivo, celular real ni página publicada.

### H8. Calificar, aprender y medir ventaja. Estado: HECHA (26 dic 2026)
- Como en NBA y NFL: corregir solo con suficientes casos y mejora fuera de muestra.

- Hecho: sports/nhl/ventaja.py (lo corre pagina.py en cada Actualizar), NHL > Rendimiento y tests/test_ventaja.py.
- Califica la última foto antes del partido. Corrige (mercados de dos vías y jugadores) con 200 casos, 15 fechas y
  mejora en la segunda mitad. Las fotos se guardan sin corregir. Ventaja: apuesta simulada, compuerta de 200 casos.
- Hace falta Cargar_NHL.cmd (resultados) antes de Actualizar.cmd; para el cierre, Actualizar en las 3 h previas.
- Los datos están en datos/nhl.sqlite (no se sube a GitHub): si se borra, se pierde la medición.
- Probado: pruebas, ensayo con 165 partidos reales ya jugados (fotos y momios simulados) y navegador a 390 px. NO
  probado: Windows, ESPN en vivo, celular real, página publicada ni fotos guardadas de verdad antes de un partido.

## Mejoras para después (no antes de H8)
xg propio desde la jugada por jugada, líneas y compañeros en el hielo, y lo que salga de las investigaciones
que mande el usuario.
