# Progreso

## Hecho
- Fase 0: publicación con verificación.
- Fase 1 (parcial): ESPN (partidos, cuartos, cajas, lesiones, líneas), calendario NBA de respaldo, caché,
  último dato bueno, correcciones.csv, Cargar_historial.cmd. Probado solo con datos de ejemplo.

- Fase 2: sports/nba/modelo.py y proyeccion.py; parámetros y prueba en sports/nba/parametros.json.
  Prueba 2025-26 y 2026-27: 67.0% de acierto, error de margen 11.17 (Elo 66.3% y 11.58).

- Estrellas: revisado por el usuario; no requiere cambios (no aplicar el parche anterior).
- Fase 3 (programada, 24 dic 2026): sports/nba/cuartos.py con tablas `periodos` y `minutos`, panel de cuartos y
  mitades en la página y `Calibrar_cuartos.cmd`. Probada solo con ligas inventadas (6 pruebas).
- Prueba real de fase 3 (774 partidos finales): efecto de equipo ACTIVADO; rotación DESACTIVADA. Error por
  equipo y cuarto 4.744 (parejo 4.792, liga 4.868). Spread por cuarto casi igual que parejo (6.680 vs 6.686):
  las diferencias entre cuartos son pequeñas y no se exageran.
- Fase 4 (24 dic 2026): sports/nba/picks.py (simulación, candidatos, embudo), tabla `tiros`, tabla `candidatos`,
  revisión de línea y "Mi registro" en la página, `Calibrar_picks.cmd`. Probada solo con datos inventados.

## Pendiente
- Revisar en la página que los cuartos muestren el efecto de equipo ya activado.
- Comparar el diseño de cuartos con la imagen de referencia (no llegó adjunta).
- Cuartos: probabilidades con aproximación normal (no hay simulación todavía); la prueba supone que se sabía
  quién iba a jugar.
- Confirmar en la compu real el PDF oficial con partidos del día.
- Fase 2: falta comparar contra líneas históricas; la probabilidad de dudosos es un supuesto; quinteto probable u
  oficial no implementado.
- Picks: ejecutar Cargar_historial.cmd (vuelve a bajar las cajas) y luego Calibrar_picks.cmd.
- Picks: el aumento de tiros por bajas y las probabilidades de paliza, faltas y límite son supuestos (config.json);
  la calibración no incluye bajas ni rival; datos.json crece unos 45 KB por partido.
- Fases 5 a 7: interfaz, ventaja, cierre.

## Errores conocidos
- Fase 4: calibración con bajas y rival, contraste con historial y "a su ritmo" agregados; falta correr
  Calibrar_picks.cmd con datos reales. Los pesos ya están en config.json, pero siguen sin justificarse con pruebas.
- Corregidos: calendario de respaldo, descartes duros en picks, pruebas antes de actualizar.
- 2 pruebas de estrellas omitidas (ajuste no aplicado).
- Resto de huecos de las fases 0 a 4: ver AUDITORIA.md.
