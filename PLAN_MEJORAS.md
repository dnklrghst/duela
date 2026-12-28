# Plan de mejoras (28 dic 2026)

Acordado con el usuario. Regla general: probar en temporadas o fechas que no se usaron para ajustar,
y activar un cambio solo si mejora.

## Hecho: interfaz de NFL, NHL y Soccer (28-dic-2026)

## Interfaz (NBA) — hecha
- [x] Cada partido dividido en Recomendación, Líneas, Equipos y Cuartos.
- [x] Recomendaciones compactas; los argumentos se abren en "Por qué".
- [x] Rendimiento con resumen en español sencillo; lo técnico en "Ver detalles técnicos".

## Análisis, en este orden
- [x] A1. Probar los argumentos de sports/nba/recomendar.py (sus pesos son supuestos). Con las temporadas
      guardadas en datos/: ¿cada argumento sube el porcentaje de aciertos? Quitar los que no. Corre en la PC del usuario.
- [x] A2. Mejorar la proyección de minutos (falla ~4.8 por jugador): descanso, palizas, cambios de rotación.
- [x] A3. Probabilidad conjunta de picks del mismo partido (avisar cuáles van ligados).
- [x] A4. En todos los deportes, comparar contra la línea final antes del partido.
- [ ] A5. Revisar resultados de soccer y NHL (pedir capturas de Rendimiento antes de cambiar nada).
- NFL: no tocar más el modelo de equipos; ver primero cómo salen los picks de jugador.

## Otras mejoras
- [ ] O1. Momios estimados realistas con capturas del usuario (PLAN_RECOMENDACIONES.md, R4).
- [ ] O2. Anotar en "Mi registro" con un toque desde la recomendación; ganancia real por sección.
- [ ] O3. Guardar el momio del usuario y el final antes del partido en picks de jugador.
- [ ] O4. Señal en observación (sin recomendarla): "menos triples" tras un juego de 2 o más triples abajo de su
      promedio de 10. Viene de la investigación de un amigo; solo nov-dic 2026, sin comprobar.
