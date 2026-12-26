# Plan: picks de jugador en NFL (para la IA que programe)

Antes de empezar: lee AGENTS.md, REGLAS_HEREDADAS.md, PROGRESO.md y las reglas de sports/nfl/PROMPT.md (siguen
valiendo). Una fase por sesión; al terminar, actualiza PROGRESO.md y este archivo (Estado) y detente. No rehagas las
fases 1 a 7 de equipo.

Mercados: yardas de pase, pases completos, yardas por carrera, acarreos, recepciones y yardas por recepción.
Anotador de touchdown queda para después.

No hay historial gratuito de líneas de jugador: se puede probar si Duela proyecta bien y si sus probabilidades
aciertan, pero NO si gana dinero. Todo dice "práctica". Nunca inventar líneas de casas.

## P1. Datos de jugador. Estado: pendiente
- nflverse: releases/download/stats_player/stats_player_week_AAAA.csv.gz (comprobado con 2025: player_id, team,
  opponent_team, attempts, completions, passing_yards, carries, rushing_yards, targets, receptions, receiving_yards).
- Guardar 2016-hoy en datos/nfl_historial.sqlite; Cargar_NFL.cmd la baja. Snaps y lesiones ya los baja ajustes.py.
- Listo cuando: carga real, sin duplicados, abreviaturas como ESPN, correr dos veces no cambia nada.

## P2. Proyecciones. Estado: pendiente
- Volumen del equipo (pases y carreras) x parte del jugador (targets, acarreos) x eficiencia acercada al promedio.
- Ajuste por rival y por bajas (repartir la parte del que falta, sin crear volumen).
- Ajuste 2016-2022, examen 2023-2025, caminando en el tiempo; prueba que falle si se usa información posterior.
- Referencia: promedio reciente del propio jugador. Listo cuando: error contra la referencia con intervalo por
  mercado. El mercado que no le gane se muestra con el promedio y se dice.

## P3. Probabilidades. Estado: pendiente
- Las yardas no son curva normal (muchos ceros y colas largas): usar los errores reales por tipo de jugador.
- Listo cuando: en 2023-2025, lo que dice 60/70/80% sale cerca, por mercado. Lo que no, marcado "sin calibrar".

## P4. Picks en la página. Estado: pendiente
- Alta probabilidad y Oportunidades como en NBA (sports/nba/picks.py es el ejemplo), con línea estimada, momio
  mínimo, razón y calidad de la muestra. Captura manual de línea y momio, solo en el navegador.
- Escribir en docs/nfl.json y docs/nfl.js (pestaña NFL). No tocar datos.json de la NBA. Vista a 390 px.

## P5. Calificar y aprender. Estado: pendiente
- Como sports/nba/aprendizaje.py: foto inmutable de los picks antes del partido, calificar con las estadísticas
  reales (no jugó = anulado), error de proyección y corrección por mercado solo si pasa la prueba fuera de muestra
  (200 casos y 15 fechas; en NFL "fecha" = día con partidos, así que tardará casi una temporada).
- Reusar copiando, o moviendo a core/ solo con permiso del usuario y pruebas de NBA en OK.
