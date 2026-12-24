# Arquitectura (Fase 0)
- `core/`      piezas compartidas: utilidades, publicación en GitHub, verificación de la página publicada.
- `sports/nba` módulo de NBA (vacío en Fase 0). Otros deportes irán en carpetas hermanas.
- `docs/`      la página (GitHub Pages publica esta carpeta). Lee un solo archivo pequeño: `datos.json`.
- `datos/`     almacén local (fuera de Git). `privado/` momios y capturas del usuario (fuera de Git).
- `actualizar.py` genera datos, sube a GitHub sin forzar y verifica que la página publicada cambió.
- `config.json` configuración única (usuario, repositorio, rama, tiempos de verificación).
- `tests/`     pruebas (python -m unittest discover -s tests).
