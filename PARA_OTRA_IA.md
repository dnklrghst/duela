# Relevo para otra IA

## El usuario
Habla español, no sabe programar, usa Windows y plan gratis (cuidar tokens). Quiere archivos listos para copiar,
pasos simples y análisis honesto. Nunca prometer ganancias.

## Antes de tocar nada
Leer AGENTS.md, REGLAS_HEREDADAS.md, PROGRESO.md y PLAN_MEJORAS.md.

## Tarea actual: A1
1. El usuario corre Probar_argumentos.cmd y manda datos/resultado_argumentos.txt.
2. En sports/nba/recomendar.py (total, spread, equipos, evaluar_jugador):
   - NO SUMA: quitar su peso en la decisión. Puede seguir como dato informativo solo si no se presenta como apoyo.
   - AYUDA: conservar. En equipos se midió contra la proyección de Duela, no contra la línea: no decir que da ventaja.
   - NO SE SABE o POCOS CASOS: no subirle peso.
   - Si sale al revés (claramente negativo) no voltear el signo sin probarlo en otras fechas.
3. No quitar picks ni secciones, ni cambiar qué se muestra como "Alta probabilidad" (lo pidió el usuario).
4. Pruebas: python -m unittest discover -s tests

## Después
A2 a A5 de PLAN_MEJORAS.md. Pendiente aparte: afinar el "Momio aprox." con más capturas (momioAprox en docs/index.html).
