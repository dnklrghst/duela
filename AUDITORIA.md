# Auditoría de las fases 0 a 4

24 de diciembre de 2026. Se revisó el código del `.rar` más los cambios de la fase 4 entregados en el chat. No se vio la base de datos ni la computadora del usuario.

## Fallas
- El calendario de respaldo (NBA) detiene la actualización con `KeyError: 'id'` cuando hay proyector. Comprobado. Además ese respaldo no trae nombres de equipo, así que saldría sin lesiones.
- Picks: descartan por completo a jugadores con menos de 8 partidos, menos de 14 minutos o recién traspasados. La regla 7 prohíbe descartes duros por muestra chica.
- `Actualizar.cmd` no ejecuta las pruebas, y el plan pide “calcular, probar, generar”.

## Falta por fase
**0. Publicación.** Ejecutar las pruebas al actualizar. No comprobable aquí: tres actualizaciones verificadas y tareas viejas desactivadas.

**1. Datos.** No usa `nba_api` (usa ESPN). Sin captura manual de líneas. Sin alerta de jugador en dos equipos. Falta confirmar el reporte oficial (PDF) en la computadora real.

**2. Partido y bajas.** Sin detección de cambio de entrenador o rotación. Sin medición con y sin el ausente. Dudosos con probabilidad fija, sin simular con y sin él. Viajes y altitud no entran al modelo (solo noches seguidas). Sin momento de temporada, calidad de tiro ni riesgo de paliza. Quinteto solo estimado. Sin comparación contra líneas de cierre ni contra “promedio”. La única alarma es la nota de diferencia grande con la casa.

**3. Cuartos.** Aproximación normal, sin simulación. Rotación desactivada porque no mejoró (esto cumple el plan). Falta revisar en la página el efecto por equipo. Faltan estadísticas de equipo visibles más allá de ritmo, ataque y defensa por cuarto.

**4. Picks.** Calibración sin bajas ni rival. Sin contraste estadístico entre modelo e historial. “Lo que necesita para cumplir” muestra lo proyectado, no lo necesario. Aumento de tiros, paliza, faltas y límite son supuestos; varios pesos están fijos en el código y no en `config.json`. Marcador y picks se calculan por separado.

## Orden propuesto
1. Las tres fallas.
2. Fase 4.
3. Fases 1 y 2.
4. Simulación única (fases 2 a 4).

Las líneas de cierre históricas dependen de hallar una fuente gratuita. Si no la hay, se deja dicho en la página.
