# Plan: picks de jugador, puntos por equipo, mitades y cuartos en NFL (para la IA que programe)

Antes de empezar: lee AGENTS.md, REGLAS_HEREDADAS.md, PROGRESO.md y las reglas de sports/nfl/PROMPT.md (siguen
valiendo). Una fase por sesión; al terminar, actualiza PROGRESO.md y este archivo (Estado) y detente. No rehagas las
fases 1 a 7 de equipo.

Mercados: yardas de pase, pases completos, yardas por carrera, acarreos, recepciones, yardas por recepción anotador de touchdown (en cualquier momento; 2 o más), intercepciones lanzadas, pases de TD del QB y yardas por
carrera + recepción. Además (P6): puntos por equipo, primera mitad y cuartos.

No hay historial gratuito de líneas de jugador: se puede probar si Duela proyecta bien y si sus probabilidades
aciertan, pero NO si gana dinero. Todo dice "práctica". Nunca inventar líneas de casas.

## P1. Datos de jugador. Estado: HECHA (25 dic 2026), no la rehagas
- jugadores.py, tabla `jugadores` (2016-hoy). Columnas de nflverse; solo ofensiva o quien anotó.
- Para P2: anotador = rushing+receiving+special_teams+def+fumble_recovery TDs (passing_tds no). `snaps` (ajustes.py)
  identifica por nombre y `jugadores` por player_id: unir por temporada, semana, equipo y nombre, y medir cuántos no
  cruzan. Quien jugó sin tocar el balón no siempre aparece: revisar con snaps.
- nflverse: releases/download/stats_player/stats_player_week_AAAA.csv.gz (comprobado con 2025: player_id, team,
  opponent_team, attempts, completions, passing_yards, carries, rushing_yards, targets, receptions, receiving_yards, rushing_tds, receiving_tds, passing_tds, passing_interceptions).
- Guardar 2016-hoy en datos/nfl_historial.sqlite; Cargar_NFL.cmd la baja. Snaps y lesiones ya los baja ajustes.py.
- Listo cuando: carga real, sin duplicados, abreviaturas como ESPN, correr dos veces no cambia nada.

## P2. Proyecciones. Estado: HECHA (25 dic 2026), no la rehagas
- proyecciones.py (motor: Estado.proyectar sirve para partidos futuros), evaluar_jugadores.py, parametros_jugadores.json
  (incluye qué mercado usa modelo o promedio) e INFORME_JUGADORES.md. Elegido con 2017-2022 (2016 arranca).
- En 2023-2025 el modelo gana al promedio en los 11 mercados. Ojo: la prueba sabe quién participó; en vivo hay que
  quitar a los lesionados. No se usaron datos de zona de anotación (posible mejora para TD).
- Para P3: recorrer() da proyección y resultado de cada caso; usar 2017-2022 para las distribuciones.
- Volumen del equipo (pases y carreras) x parte del jugador (targets, acarreos) x eficiencia acercada al promedio.
- Ajuste por rival y por bajas (repartir la parte del que falta, sin crear volumen).
- Ajuste 2016-2022, examen 2023-2025, caminando en el tiempo; prueba que falle si se usa información posterior.
- Anotador de TD: TD esperados del equipo (según puntos proyectados) x parte del jugador en acarreos y targets
  cerca de la zona de anotación (sale de la tabla `jugadas` o se agrega su columna). Un pase de TD no cuenta para
  el QB; su carrera sí. Referencia: frecuencia reciente del jugador.
- Intercepciones y pases de TD: conteos pequeños; intentos proyectados x tasa muy acercada al promedio (y lo que
  permite el rival). Carrera + recepción: sale de la misma simulación, no sumando dos líneas por separado.
- Referencia: promedio reciente del propio jugador. Listo cuando: error contra la referencia con intervalo por
  mercado. El mercado que no le gane se muestra con el promedio y se dice.

## P3. Probabilidades. Estado: HECHA (25 dic 2026), no la rehagas
- probabilidad_jugadores.py y distribuciones_jugadores.json (mas_y_empate(dist, mercado, proyección, línea) y
  anota(dist, promedio)). `calibrado` en parametros_jugadores.json dice qué bandas salen; el resto va marcado.
- Para P4: mostrar 'sin calibrar' donde no esté la banda; línea estimada = mediana de los últimos 10.
- Anotador: probabilidad de 1+ y de 2+, calibrada aparte; la mayoría queda bajo 50%, así que va en su propia
  lista con momio mínimo, no en "Alta probabilidad".
- Las yardas no son curva normal (muchos ceros y colas largas): usar los errores reales por tipo de jugador.
- Listo cuando: en 2023-2025, lo que dice 60/70/80% sale cerca, por mercado. Lo que no, marcado "sin calibrar".

## P4. Picks en la página. Estado: HECHA (26 dic 2026), no la rehagas
- picks.py (lo llama pagina.py), pestaña NFL > Jugadores. Plantilla probable: jugó el último partido o 3 de los
  últimos 4, menos fuera/dudoso improbable. Simulado así en 2023-2025 la calibración baja un poco (error 1.0 puntos
  contra 0.8 sabiendo quién jugó).
- Ya guarda fotos inmutables antes de cada partido (datos/nfl.sqlite, tabla picks_fotos): P5 solo califica.
- Falta verlo con lesionados de ESPN en vivo. Un titular que vuelve tras faltar varias semanas no sale (salvo QB).
- Alta probabilidad y Oportunidades como en NBA (sports/nba/picks.py es el ejemplo), con línea estimada, momio
  mínimo, razón y calidad de la muestra. Captura manual de línea y momio, solo en el navegador.
- Escribir en docs/nfl.json y docs/nfl.js (pestaña NFL). No tocar datos.json de la NBA. Vista a 390 px.

## P5. Calificar y aprender. Estado: HECHA (26 dic 2026), no la rehagas
- aprendizaje.py (lo llama picks.py). Se activó con 200 casos y 8 SEMANAS (no 15 fechas) por mercado.
- Simulación 2023-2025 de los picks tal como se eligen en vivo: alta dice 86.2% y sale 85.0%; difiere dice 65.9% y
  sale 63.6%. Falta verlo con partidos reales.
- Como sports/nba/aprendizaje.py: foto inmutable de los picks antes del partido, calificar con las estadísticas
  reales (no jugó = anulado), error de proyección y corrección por mercado solo si pasa la prueba fuera de muestra
  (200 casos y 15 fechas; en NFL "fecha" = día con partidos, así que tardará casi una temporada).
- Reusar copiando, o moviendo a core/ solo con permiso del usuario y pruebas de NBA en OK.

## P6. Puntos por equipo, primera mitad y cuartos. Estado: HECHA (26 dic 2026), no la rehagas
- periodos.py, parametros_periodos.json (se sube con el código), INFORME_PERIODOS.md; historial.py guarda la tabla
  `periodos` (la primera vez vuelve a bajar las temporadas pasadas). Página: NFL > Cuartos (`periodos` en nfl.json).
- Examen 2023-2025: gana al promedio de liga en error de puntos y en quién gana, salvo el 4º cuarto (no concluyente
  en puntos; con Duela tampoco en ganador). Lo que no calibra va marcado "sin calibrar".
- Falta: verlo en Windows, en un celular real y publicado.
No depende de P1 a P5 (usa el modelo de equipo ya hecho); se puede adelantar si el usuario lo pide.
- Puntos por equipo: de la distribución de margen y total ya calibrada; deben cuadrar con spread y total.
- Mitades y cuartos: falta el marcador por periodo (sacarlo de la jugada por jugada: agregar esas columnas en
  historial.py). Respetar empates y marcadores típicos (0, 3, 7, 10); no usar curva normal.
- Ajuste 2016-2022, examen 2023-2025, contra una referencia simple (promedio de liga por periodo). Cuartos y mitad
  deben sumar el partido. Lo que no calibre se marca así. Sin líneas históricas: todo "práctica".
- Mostrar en la pestaña NFL con momio justo y captura manual.

## P7. TDs, goles de campo, pérdidas y capturas por partido. Estado: HECHA (26 dic 2026), no la rehagas
- conteos.py, parametros_conteos.json (se sube con el código), INFORME_CONTEOS.md. Cargar_NFL.cmd baja los totales por
  equipo (nflverse stats_team). Página: NFL > Partido (`conteos` en nfl.json).
- Goles de campo y pérdidas casi no mejoran al promedio de la liga: la página lo dice. No se califican todavía.
