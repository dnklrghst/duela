"""Descarga tres temporadas. Se puede cerrar y volver a abrir: continúa donde quedó."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util  # noqa: E402
from core.fuentes import Consulta  # noqa: E402
from sports.nba import datos  # noqa: E402


def main():
    cfg = util.cargar_config(RAIZ)
    consulta = Consulta(RAIZ / "datos" / "cache", cfg.get("pausa_s", 2), cfg.get("espera_s", 12))
    db = datos.abrir(RAIZ)
    print("1) Partidos y marcadores por cuarto (puede tardar 30 minutos o más)")
    restan = datos.cargar_calendario(db, consulta, cfg.get("temporadas_historial", 3), util.ahora_utc(), 100000, util.hablar)
    print("2) Jugadores, minutos y datos por periodo (puede tardar varias horas; puedes cerrar y seguir después)")
    total = 0
    while True:
        n = datos.cargar_cajas(db, consulta, 50)
        total += n
        faltan = db.execute("SELECT COUNT(*) FROM partidos WHERE estado='final' AND (caja=0 OR detalle=0 OR id NOT IN (SELECT partido FROM tiros)) AND tipo IN (2,3,5)").fetchone()[0]
        print("   cargados %d, faltan %d" % (total, faltan))
        if not n:
            break
    if consulta.bloqueadas:
        print("La fuente pidió parar. Espera una hora y vuelve a abrir este archivo.")
    print("Terminado. Ahora ejecuta Actualizar.cmd.")


if __name__ == "__main__":
    main()
