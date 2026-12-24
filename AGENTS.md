# Reglas para quien programe este proyecto
- Una sola carpeta, un solo repositorio, una sola forma de publicar (Actualizar.cmd). Sin parches en zip.
- El proyecto vive en C:\Duela, fuera de OneDrive. Rutas relativas siempre.
- Solo biblioteca estándar de Python hasta que una fase pida otra cosa; cada dependencia nueva se justifica.
- Nunca forzar push (no usar --force). Si hay conflicto, explicarlo.
- Umbrales y pesos en config.json. Pruebas en tests/ (python -m unittest discover -s tests).
- Cumplir REGLAS_HEREDADAS.md. Mantener PROGRESO.md corto. Una fase por sesión; detenerse al terminar.
- Los momios reales del usuario viven en privado/ y nunca se suben a GitHub.
