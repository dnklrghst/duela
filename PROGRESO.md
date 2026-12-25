# Progreso

## Hecho (fases 0 a 4)
- Fase 0: publicación con verificación; las pruebas corren antes de actualizar.
- Fase 1: datos de ESPN, PDF oficial, calendario de respaldo, caché, último dato bueno, correcciones.csv,
  aviso de jugador en dos plantillas.
- Fase 2: modelo en sports/nba/modelo.py. Prueba 2025-26 y 2026-27: 67.0% de acierto, error de margen 11.17
  (Elo 66.3% y 11.58). Estrellas: probado, no requiere cambios.
- Fase 3: cuartos con efecto de equipo ACTIVADO y rotación DESACTIVADA (4.744 vs 4.792 parejo).
- Fase 4: picks. Corregido el reparto de bajas (daba 3.6 min de más por jugador y 2.3 puntos de más).

## Probado y NO incluido (no mejoraba)
- Altitud y viaje: error de margen 11.170 vs 11.175 (IC90 de la mejora incluye cero). Días seguidos ya estaba.

## Calibración de picks (datos públicos de ESPN, examen 2026-27, ajustado solo con 2025-26)
- Puntos, banda 80%: antes decía 84% y salía 72%; ahora dice 83% y sale 80%.
- forma 25 -> 12 y previo_min 100 -> 20. Puntos 90% sigue optimista (muy pocos casos).

## Falta correr en la compu del usuario
- Calibrar_picks.cmd (usa sus 3 temporadas; hasta entonces todo sale como "práctica").
- Confirmar que el PDF oficial se lee en día de partidos.

## Pendiente (no hecho)
- Entrenador/rotación: no se detectan cambios. Calidad de tiro y riesgo de paliza no entran al marcador.
- Cuartos: aproximación normal, sin simulación. Marcador y picks se calculan por separado.
- Dudosos: probabilidad fija (supuesto). Paliza, faltas, límite y tiros por bajas: supuestos en config.json.
- Sin líneas históricas: no hay ventaja comprobada contra las casas.
- Para la fase 5: capturar línea del partido a mano, mostrar efecto de equipo y estadísticas por equipo,
  separar los picks de datos.json (crece unos 45 KB por partido).
