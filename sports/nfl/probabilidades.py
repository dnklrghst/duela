"""NFL fase 5: de un margen (o total) esperado a la probabilidad de cada línea.

La forma es una campana, corregida con lo que de verdad pasa en la NFL: hay resultados mucho más frecuentes
(ganar por 3, 7, 6, 10, 14). Todo se ajusta con 2016-2022 y se revisa en 2023-2025.
  python -m sports.nfl.probabilidades    muestra la revisión
"""
import json
import math
import sys
from pathlib import Path

from core import util
from sports.nfl import ajustes, historial, modelo as m

PARAMETROS = Path(__file__).with_name("parametros.json")
MARGENES = range(-70, 71)
TOTALES = range(0, 121)
AJUSTE, EXAMEN = range(2016, 2023), range(2023, 2026)


def campana(k, centro, sigma):
    return math.exp(-0.5 * ((k - centro) / sigma) ** 2)


def distribucion(centro, sigma, pesos, total=False):
    """{resultado: probabilidad}. Margen: visto desde el local y el peso depende de cuántos puntos, no de quién."""
    crudo = {k: campana(k, centro, sigma) * pesos.get(str(k if total else abs(k)), 1.0)
             for k in (TOTALES if total else MARGENES)}
    suma = sum(crudo.values())
    return {k: v / suma for k, v in crudo.items()}


def pesos_clave(casos, sigma, total, suavizado):
    """Cuántas veces más (o menos) sale cada resultado de lo que diría la campana. casos: (centro, resultado)."""
    visto, esperado = {}, {}
    for centro, real in casos:
        k = real if total else abs(real)
        visto[k] = visto.get(k, 0) + 1
        for j, p in distribucion(centro, sigma, {}, total).items():
            j = j if total else abs(j)
            esperado[j] = esperado.get(j, 0) + p
    return {str(k): round((visto.get(k, 0) + suavizado) / (esperado[k] + suavizado), 3)
            for k in esperado if esperado[k] > 1}


def mejor_sigma(casos, pesos, total):
    def castigo(s):
        return -sum(math.log(max(distribucion(c, s, pesos, total).get(r, 0), 1e-9)) for c, r in casos)
    return min((x / 4 for x in range(36, 65)), key=castigo)


def del_lado(dist, linea, sentido=1):
    """(gana, pierde, se devuelve) apostando a que sentido*resultado + linea > 0."""
    gana = sum(p for k, p in dist.items() if sentido * k + linea > 1e-9)
    empate = sum(p for k, p in dist.items() if abs(sentido * k + linea) <= 1e-9)
    return gana, max(0.0, 1 - gana - empate), empate


def total_lado(dist, linea, mas):
    return del_lado(dist, -linea, 1) if mas else del_lado(dist, linea, -1)


def momio_justo(gana, pierde):
    """Momio decimal con el que a la larga no se gana ni se pierde (el empate devuelve)."""
    return 1 + pierde / gana if gana > 0 else float("inf")


def casos(db, par, temporadas):
    """Por partido: centro según la línea de cierre y según Duela, y lo que pasó."""
    partidos = m.cargar_partidos(db)
    elo = m.elo(partidos, par["elo"])
    var = ajustes.variables(partidos, ajustes.datos(db), par["bajas"]["conf"])
    car = m.caracteristicas(partidos, m.cargar_jugadas(db, par["modelo"]["limite_wp"]), par["modelo"])
    g = [p for p in partidos if p["season"] in temporadas and m.jugado(p)
         and p["spread_line"] is not None and p["total_line"] is not None]
    return {
        "margen": [(p["spread_line"], p["home_score"] - p["away_score"]) for p in g],
        "margen_duela": [(ajustes.margen(elo[p["game_id"]], var[p["game_id"]], par["bajas"]["coef"]),
                          p["home_score"] - p["away_score"]) for p in g],
        "total": [(p["total_line"], p["home_score"] + p["away_score"]) for p in g],
        "total_duela": [(m.proyectar(car[p["game_id"]], par["coef"])[1], p["home_score"] + p["away_score"])
                        for p in g],
    }


def ajustar(db, par):
    c = casos(db, par, AJUSTE)
    salida = {}
    for nombre, total, suavizado in (("margen", False, 3), ("total", True, 20)):
        sigma = mejor_sigma(c[nombre], {}, total)
        pesos = pesos_clave(c[nombre], sigma, total, suavizado)
        salida[nombre] = {"pesos": pesos, "sigma": mejor_sigma(c[nombre], pesos, total),
                          "sigma_duela": mejor_sigma(c[nombre + "_duela"], pesos, total)}
    return salida


def revisar(db, par):
    """Compara lo que se predijo con lo que pasó, en líneas principales y alternas."""
    c = casos(db, par, EXAMEN)
    lineas = ["Revisión 2023-2025 (%d partidos). Se predijo / pasó." % len(c["margen"])]
    for titulo, clave, total in (("Margen, desde la línea", "margen", False),
                                 ("Margen, desde Duela", "margen_duela", False),
                                 ("Total, desde la línea", "total", True),
                                 ("Total, desde Duela", "total_duela", True)):
        x = par["prob"]["total" if total else "margen"]
        sigma = x["sigma_duela" if clave.endswith("duela") else "sigma"]
        lineas += ["", titulo]
        for mover in (-7, -3.5, 0, 3.5, 7):
            predicho = paso = n = 0.0
            for centro, real in c[clave]:
                corte = math.floor(centro + mover) + 0.5   # línea de .5: no hay empate
                dist = distribucion(centro, sigma, x["pesos"], total)
                predicho += sum(p for k, p in dist.items() if k > corte)
                paso += real > corte
                n += 1
            lineas.append("  pasar de %+4.1f: %4.1f%% / %4.1f%%" % (mover, 100 * predicho / n, 100 * paso / n))
    x = par["prob"]["margen"]
    for clave in (3, 7):
        g = [(centro, real) for centro, real in c["margen"] if abs(abs(centro) - clave) < 0.1]
        if g:
            pred = sum(del_lado(distribucion(s, x["sigma"], x["pesos"]), -s)[2] for s, _ in g) / len(g)
            lineas.append("Empate con línea de %d: %.1f%% / %.1f%% (%d partidos)"
                          % (clave, 100 * pred, 100 * sum(real == s for s, real in g) / len(g), len(g)))
    return "\n".join(lineas)


if __name__ == "__main__":
    db = historial.abrir(util.RAIZ)
    util.hablar(revisar(db, json.loads(PARAMETROS.read_text(encoding="utf-8"))))
    db.close()
    sys.exit(0)
