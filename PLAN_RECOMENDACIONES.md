# Plan: momios realistas y recomendaciones (NBA)

Estado: R1, R2 y R3 hechas (28 dic 2026). Falta R4, momios estimados.

## Lo que pidió el usuario
1. Que los momios sugeridos se parezcan a los reales: la casa que usa para "Alta probabilidad"
   y la de líneas alternas para "Oportunidades" arriba de 1.30.
2. Por partido, una recomendación con argumentos en: total, spread, total de cada equipo,
   picks de alta probabilidad y picks de oportunidad (spread, totales y jugadores).
3. De toda la jornada, las 5 mejores de cada una de esas secciones.

## Datos sobre los momios
- El número actual es (1 + 0.05) / probabilidad: el mínimo que convendría, no lo que paga una casa.
- No se ha encontrado una fuente gratis de momios de sus casas. No sacar datos de las casas a la fuerza.
- Paso A: el usuario manda unas 30 capturas (jugador, mercado, línea, momio, casa) de cada tipo.
- Paso B: ajustar "momio probable" contra la probabilidad de Duela, por casa y por mercado.
  Probar con capturas que no se usaron para ajustar. Mostrarlo siempre como estimado.
- Reglas del proyecto: un solo campo "Momio", sin nombres de casas en la página, nunca inventar momios.

## Recomendaciones
- Elegir solo entre picks que ya salen del análisis numérico.
- Argumentos solo con datos calculados: lo que permite el rival, bajas y minutos, descanso,
  posible paliza, forma reciente e historial contra esa línea. Si un dato falta, no se menciona.
- Mostrar también el principal argumento en contra.
- No juntar picks del mismo jugador que suban o bajen juntos.
- Top 5: máximo 2 por partido en cada sección.
- Guardar cada recomendación antes del partido y calificarla. "En sombra" hasta tener muestra.
- Comparar contra los picks sin recomendar: si no aciertan más, decirlo en la página.

## Orden
R1 reglas de elección y argumentos (partido) → R2 top 5 de la jornada → R3 calificación →
R4 momios estimados (necesita las capturas).
