"""Utilidades comunes. Solo biblioteca estándar de Python (sin instalar nada)."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def ahora_utc():
    return datetime.now(timezone.utc)


def leer_json(ruta, defecto=None):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def guardar_json(ruta, obj):
    """Escribe de forma segura: primero un archivo temporal y luego lo reemplaza."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, ruta)


def cargar_config(raiz=RAIZ):
    cfg = leer_json(Path(raiz) / "config.json")
    if cfg is None:
        raise SystemExit("No se pudo leer config.json. Ejecuta Instalar.cmd primero.")
    return cfg


def carpeta_peligrosa(raiz=RAIZ):
    """True si la carpeta está dentro de OneDrive (puede bloquear archivos de Git)."""
    texto = str(Path(raiz).resolve()).lower()
    onedrive = os.environ.get("OneDrive", "").lower()
    return "onedrive" in texto or (onedrive and texto.startswith(onedrive))


def hablar(msg, fin="\n"):
    sys.stdout.write(msg + fin)
    sys.stdout.flush()
