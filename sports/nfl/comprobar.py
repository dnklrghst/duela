"""Recalcula las cifras de INVESTIGACION.md marcadas [MÍO]. Uso: python -m sports.nfl.comprobar
Necesita datos/cache_nfl/games.csv (lo baja el recolector). No modifica nada."""
import csv
import math
import statistics as st

from core import util


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def margen(r):
    return float(r["home_score"]) - float(r["away_score"])


def puntos(r):
    return float(r["home_score"]) + float(r["away_score"])


def elo(jugados):
    """Elo sencillo (sin ajustar parámetros). Predice cada partido ANTES de usar su resultado."""
    fuerza, temporada, salida = {}, None, []
    for r in jugados:
        s = int(r["season"])
        if s != temporada:
            fuerza = {k: 1500 + (v - 1500) * 2 / 3 for k, v in fuerza.items()}
            temporada = s
        h, a, m = r["home_team"], r["away_team"], margen(r)
        dif = fuerza.get(h, 1500) - fuerza.get(a, 1500) + (48 if r["location"] == "Home" else 0)
        linea = num(r["spread_line"])
        if linea is not None and 2015 <= s <= 2025:
            salida.append((dif / 25, linea, m))
        real = 1 if m > 0 else 0 if m < 0 else 0.5
        k = 20 * math.log(abs(m) + 1) * 2.2 / (0.001 * (dif if real == 1 else -dif) + 2.2)
        cambio = k * (real - 1 / (1 + 10 ** (-dif / 400)))
        fuerza[h], fuerza[a] = fuerza.get(h, 1500) + cambio, fuerza.get(a, 1500) - cambio
    return salida


def principal():
    ruta = util.RAIZ / "datos" / "cache_nfl" / "games.csv"
    if not ruta.exists():
        print("Falta el archivo: corre primero Actualizar.cmd (o python -m sports.nfl.recolector).")
        return 1
    with ruta.open(encoding="utf-8", newline="") as f:
        jugados = [r for r in csv.DictReader(f) if r["home_score"] not in ("", "NA")]
    print("Partidos jugados:", len(jugados), "hasta", jugados[-1]["gameday"])
    entre = lambda a, b: [r for r in jugados if a <= int(r["season"]) <= b]

    g = entre(2015, 2025)
    print("\n%% por diferencia final, 2015-2025 (%d partidos):" % len(g),
          {k: round(100 * sum(abs(margen(r)) == k for r in g) / len(g), 1) for k in (3, 6, 7, 10, 14)})
    print("Ventaja local en puntos:", {s: round(st.mean(margen(r) for r in entre(s, s) if r["location"] == "Home"), 2)
                                       for s in range(2015, 2027) if entre(s, s)})
    for nombre, col, real in (("spread", "spread_line", margen), ("total", "total_line", puntos)):
        x = [real(r) - num(r[col]) for r in g if num(r[col]) is not None]
        print("Cierre %s: error medio %.2f, desviación %.2f, sesgo %+.2f" %
              (nombre, st.mean(map(abs, x)), st.pstdev(x), st.mean(x)))

    x = elo(jugados)
    print("\nError medio de margen 2015-2025: Elo %.2f, cierre %.2f, 'local por 2' %.2f" % (
        st.mean(abs(p - m) for p, _, m in x), st.mean(abs(l - m) for _, l, m in x), st.mean(abs(2 - m) for *_, m in x)))
    for minimo in (0, 3, 6):
        casos = [(p > l) == (m > l) for p, l, m in x if abs(p - l) >= minimo and m != l and p != l]
        print("Elo contra el spread, separación >= %d: %d casos, acierta %.1f%% (empatar pide 52.4%%)" %
              (minimo, len(casos), 100 * sum(casos) / len(casos)))

    print("\nViento MEDIDO el día del partido (no es pronóstico), al aire libre:")
    viento = [r for r in g if r["roof"] in ("outdoors", "open") and num(r["wind"]) is not None and num(r["total_line"])]
    for a, b in ((0, 9), (10, 14), (15, 19), (20, 99)):
        s = [r for r in viento if a <= num(r["wind"]) <= b]
        bajo = sum(puntos(r) < num(r["total_line"]) for r in s)
        alto = sum(puntos(r) > num(r["total_line"]) for r in s)
        print("  %d-%d mph: %d partidos, bajas %.1f%%" % (a, b, len(s), 100 * bajo / (bajo + alto)))

    g = [r for r in entre(2011, 2025) if r["game_type"] == "REG" and r["location"] == "Home" and num(r["spread_line"]) is not None]
    print("\nDescanso 2011-2025 (margen local menos lo que decía la línea):")
    for nombre, c in (("local descansó 3+ días más", lambda d: d >= 3), ("parejo", lambda d: -3 < d < 3),
                      ("visita descansó 3+ días más", lambda d: d <= -3)):
        s = [r for r in g if c(int(r["home_rest"]) - int(r["away_rest"]))]
        print("  %s: %d partidos, %+.2f" % (nombre, len(s), st.mean(margen(r) - num(r["spread_line"]) for r in s)))
    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
