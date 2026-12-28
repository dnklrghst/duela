"""A3: ¿qué picks del mismo partido van ligados? Se mide cuántas veces salieron los dos contra lo que saldría si
fueran independientes. No cambia nada: escribe datos/resultado_ligados.txt."""
import sys
from datetime import date
from itertools import combinations
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util  # noqa: E402
from herramientas import calibrar_picks  # noqa: E402
from sports.nba import datos, picks  # noqa: E402

MINIMO = 500   # parejas
LIGA = 0.02    # 2 puntos de probabilidad; menos no vale un aviso
SIMPLES = ("pts", "reb", "ast", "tri")


def recoger(hist, cfg, marcadores):
    """{partido: {(jugador, mercado): (equipo, lado, acierto - probabilidad)}}. De cada uno, la línea alta si hay."""
    quien = {id(f): j for j, filas in hist.items() for f in filas}
    juegos = {}

    def ver(**c):
        cd = c["cd"]
        if not cfg["oportunidad_min"] <= cd["p"] <= cfg["alta_max"]:
            return
        partido = (c["dia"],) + tuple(sorted((c["eq"], c["rival"])))
        llave = (quien[id(c["previas"][-1])], c["mercado"])
        lista = juegos.setdefault(partido, {})
        if llave not in lista or cd["alterna"]:
            lista[llave] = (c["eq"], cd["lado"], c["gano"] - cd["p"])

    calibrar_picks.medir(hist, cfg, objetivo=marcadores, ver=ver)
    return juegos


def parejas(juegos):
    """{tipo de pareja: {día: [suma, parejas]}}."""
    sale = {}
    for partido, lista in juegos.items():
        for (a, x), (b, y) in combinations(sorted(lista.items()), 2):
            if a[0] == b[0]:
                quien = "Mismo jugador"
            elif a[1] in SIMPLES and b[1] in SIMPLES:
                quien = "Compañeros" if x[0] == y[0] else "Rivales"
            else:
                continue
            tipo = (quien, " y ".join(sorted((a[1], b[1]))), "mismo lado" if x[1] == y[1] else "lados contrarios")
            s = sale.setdefault(tipo, {}).setdefault(partido[0], [0.0, 0])
            s[0] += x[2] * y[2]
            s[1] += 1
    return sale


def reporte(tabla):
    if not tabla:
        return ["No hay partidos suficientes. Ejecuta primero Cargar_historial.cmd."]
    sale = ["Cifra: puntos de probabilidad de que salgan LOS DOS, por encima (+) o por debajo (-) de si no",
            "tuvieran nada que ver. Solo picks de jugador, con líneas estimadas."]
    for tipo, dias in sorted(tabla.items()):
        orden = sorted(dias)
        a = np.array([dias[d] for d in orden])
        n = int(a[:, 1].sum())
        if n < MINIMO or len(orden) < 20:
            continue
        i = np.random.default_rng(1).integers(0, len(a), (1000, len(a)))
        medias = a[i, 0].sum(1) / a[i, 1].sum(1)
        bajo, alto = np.percentile(medias, [2.5, 97.5])
        media = a[:, 0].sum() / n
        mitades = [p[:, 0].sum() / p[:, 1].sum() for p in np.array_split(a, 2)]
        if bajo > 0 and min(mitades) > 0 and media >= LIGA:
            estado = "VAN JUNTOS"
        elif alto < 0 and max(mitades) < 0 and media <= -LIGA:
            estado = "SE ESTORBAN"
        elif bajo > -LIGA and alto < LIGA:
            estado = "CASI SUELTOS"
        else:
            estado = "NO SE SABE"
        sale.append("  %-14s %-9s %-16s %-12s %+5.1f (de %+.1f a %+.1f) | mitades %+.1f y %+.1f | parejas %d" % (
            *tipo, estado, 100 * media, 100 * bajo, 100 * alto, 100 * mitades[0], 100 * mitades[1], n))
    return sale


def main():
    cfg = dict(picks.CFG, **(util.cargar_config(RAIZ).get("picks") or {}))
    cfg["simulaciones"] = 2000
    db = datos.abrir(RAIZ)
    hist = picks.historial(db, datos.hoy_nba(util.ahora_utc()))
    print("Calculando... tarda bastante y la pantalla puede quedarse quieta. No la cierres.", flush=True)
    tabla = parejas(recoger(hist, cfg, calibrar_picks.marcadores(db))) if hist else {}
    texto = "\n".join(["Prueba de picks ligados, " + date.today().isoformat(), ""] + reporte(tabla))
    ruta = RAIZ / "datos" / "resultado_ligados.txt"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    print("\n" + texto + "\n\nGuardado en datos\\resultado_ligados.txt. Manda ese archivo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
