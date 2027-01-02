"""NFL: baja sola lo nuevo de nflverse (partidos, jugadas, jugadores, lesiones) como mucho una vez al día.

La llama Actualizar.cmd. Sin esto el modelo se queda con datos viejos. La primera carga completa sigue siendo
mantenimiento\\Cargar_NFL.cmd."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

from sports.nfl import ajustes, conteos, historial, jugadores, recolector as r

CADA = timedelta(hours=20)
PASOS = (historial.cargar, ajustes.cargar, jugadores.cargar, conteos.cargar)


def cargar(raiz, ahora, hablar=r.util.hablar, pasos=PASOS):
    """0 = al día; 1 = algo quedó pendiente (se reintenta en la siguiente actualización)."""
    marca = Path(raiz) / "datos" / "cache_nfl" / "al_dia.txt"
    try:
        if ahora - datetime.fromisoformat(marca.read_text(encoding="utf-8")) < CADA:
            hablar("NFL: datos de jugadores al día.")
            return 0
    except (OSError, ValueError, TypeError):
        pass
    mal = 0
    for paso in pasos:
        try:
            mal += bool(paso(raiz, ahora, hablar=hablar))
        except Exception as e:
            mal += 1
            hablar("NFL: no se pudo actualizar (%s)" % str(e)[:120])
    if mal:
        return 1
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(ahora.isoformat(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    r.util.hablar("== NFL: datos recientes ==")
    sys.exit(cargar(r.util.RAIZ, r.util.ahora_utc()))
