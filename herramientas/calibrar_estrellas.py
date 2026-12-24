"""Comprueba con partidos pasados si las bajas (sobre todo las estrellas) pesan lo correcto.

Uso:  Calibrar_estrellas.cmd            -> solo muestra el resultado
      Calibrar_estrellas.cmd --aplicar  -> además guarda el ajuste en sports/nba/parametros.json
Tarda varios minutos. No descarga nada: usa los datos que ya están en tu computadora.
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from sports.nba import datos, modelo as m  # noqa: E402
from sports.nba.proyeccion import PARAMETROS  # noqa: E402


def main(aplicar=False):
    db = datos.abrir(RAIZ)
    juegos = m.cargar(db)
    db.close()
    temps = sorted({j["temp"] for j in juegos})
    desde = temps[-2] if len(temps) >= 2 else temps[-1]
    print("Partidos cargados:", len(juegos), "· se prueba desde la temporada", desde)
    print("Recorriendo partido por partido (varios minutos)...")
    filas = m.recorrer(juegos, PARAMETROS["modelo"], desde)
    mezcla = m.ajustar_mezcla(filas, True)
    umbral = PARAMETROS.get("escala_bajas", {}).get("umbral", 2.0)
    res = m.calibrar_bajas(filas, mezcla, umbral)
    print("\nPartidos probados:", res["partidos"])
    escala = {"umbral": umbral}
    for nombre in ("estrella", "resto"):
        g = res[nombre]
        e, porque = m.escala_sugerida(g)
        escala[nombre] = e
        print("\n[%s] bajas que restan %s puntos o más" % (nombre.upper(), umbral) if nombre == "estrella"
              else "\n[RESTO] bajas menores")
        print("   partidos con ese tipo de baja:", g["juegos"], "· resta promedio del modelo:", g["punto_medio_resta"])
        print("   falta (+) o sobra (-) por cada punto que el modelo resta: %+.2f (intervalo 90%%: %+.2f a %+.2f)"
              % (g["k"], g["ic90"][0], g["ic90"][1]))
        print("   escala sugerida: %.2f · %s" % (e, porque))
    if aplicar:
        ruta = RAIZ / "sports" / "nba" / "parametros.json"
        d = json.loads(ruta.read_text(encoding="utf-8"))
        d["escala_bajas"] = escala
        d["calibracion_bajas"] = res
        ruta.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\nGuardado en sports/nba/parametros.json. Ejecuta Actualizar.cmd para publicar.")
    else:
        print("\nNo se guardó nada. Para guardar: Calibrar_estrellas.cmd --aplicar")
    return 0


if __name__ == "__main__":
    sys.exit(main("--aplicar" in sys.argv))
