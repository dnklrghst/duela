"""Guarda un ejemplo real de las respuestas de ESPN en datos/muestras.zip (solo datos públicos)."""
import json
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core.fuentes import Consulta, ErrorFuente  # noqa: E402
from sports.nba import datos  # noqa: E402


def main():
    consulta = Consulta(RAIZ / "datos" / "cache", 2, 20)
    db = datos.abrir(RAIZ)
    fila = db.execute("SELECT id FROM partidos WHERE estado='final' AND caja=1 ORDER BY dia DESC LIMIT 1").fetchone()
    pedidos = {"partido.json": datos.ESPN + "summary?event=" + fila[0],
               "plantilla.json": datos.ESPN + "teams/13/roster"}
    salida = RAIZ / "datos" / "muestras.zip"
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, url in pedidos.items():
            try:
                z.writestr(nombre, json.dumps(consulta.pedir(url, guardar=False)[0]))
                print("ok", nombre)
            except ErrorFuente as e:
                print("falló", nombre, e)
    print("Listo. Manda este archivo: " + str(salida))


if __name__ == "__main__":
    main()
