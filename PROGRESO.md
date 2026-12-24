# Progreso

## Hecho
- Fase 0: publicación con verificación.
- Fase 1 (parcial): ESPN (partidos, cuartos, cajas, lesiones, líneas), calendario NBA de respaldo, caché,
  último dato bueno, correcciones.csv, Cargar_historial.cmd. Probado solo con datos de ejemplo.

- Fase 2: sports/nba/modelo.py y proyeccion.py; parámetros y prueba en sports/nba/parametros.json.
  Prueba 2025-26 y 2026-27: 67.0% de acierto, error de margen 11.17 (Elo 66.3% y 11.58).

- Estrellas (paso 1): herramienta `Calibrar_estrellas.cmd` compara el peso de las bajas contra lo que pasó
  (con intervalo de confianza) y puede guardar `escala_bajas` en parametros.json. `Proyector.partido` la aplica.
  Probado con ligas de juguete (26 pruebas). **Falta correrla con los datos reales y revisar el resultado.**

## Pendiente
- Confirmar en la compu real el PDF oficial con partidos del día.
- Fase 2: las estrellas pesan poco (2.5 a 4 puntos); falta comparar contra líneas históricas; la
  probabilidad de dudosos es un supuesto; quinteto probable u oficial no implementado.
- Fases 3 a 7: cuartos, picks, interfaz, ventaja, cierre.

## Errores conocidos
- Ninguno registrado todavía.
