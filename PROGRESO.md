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

## Pendiente
- Primera prueba real (4415 partidos, 774 de prueba final): efecto de equipo +0.013 puntos por cuarto
  (90%: +0.008 a +0.017), pero quedó apagado por la regla de elección. Regla corregida (cada método se juzga por
  separado; cambio hecho tras ver la prueba final) y cifras por cuarto añadidas a la página.
  **Volver a correr `Calibrar_cuartos.cmd`.**
- Comparar el diseño de cuartos con la imagen de referencia (no llegó adjunta).
- Cuartos: probabilidades con aproximación normal (no hay simulación todavía); la prueba supone que se sabía
  quién iba a jugar.
- Confirmar en la compu real el PDF oficial con partidos del día.
- Fase 2: falta comparar contra líneas históricas; la probabilidad de dudosos es un supuesto; quinteto probable u
  oficial no implementado.
- Fases 4 a 7: picks, interfaz, ventaja, cierre.

## Errores conocidos
- 2 pruebas de tests/test_estrellas.py fallan: esperan el ajuste de estrellas que no se aplicó.
