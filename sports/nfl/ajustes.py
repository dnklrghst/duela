"""NFL fase 4: ajuste del margen por quarterback titular y por jugadores fuera.

Cargar_NFL.cmd lo abre para bajar de nflverse el reporte de lesiones y las jugadas en campo de cada quien.
Se suma al Elo: margen = Elo + c1*(QB) + c2*(bajas en ofensiva) + c3*(bajas en defensa).

  QB:    lo bueno que es el titular (puntos esperados por pase, con pocas jugadas se acerca a un valor bajo)
         menos el nivel de QB que el equipo ha usado últimamente, que ya está dentro del Elo.
  Bajas: parte de las jugadas recientes que cubrían los que van "Out" o "Doubtful" (sin contar QB).

Solo usa partidos de fechas anteriores. En el pasado el titular es quien SÍ inició: el examen sale algo optimista.
"""
import csv
import itertools
import re
import sys
from pathlib import Path

from core import util
from sports.nfl import historial as h, modelo as m

SNAPS = "https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{}.csv"
LESIONES = "https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_{}.csv"
FUERA = ("Out", "Doubtful")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS snaps(season INTEGER, week INTEGER, team TEXT, jugador TEXT, posicion TEXT,
                                 ofensiva REAL, defensiva REAL);
CREATE TABLE IF NOT EXISTS lesiones(season INTEGER, week INTEGER, team TEXT, jugador TEXT, posicion TEXT,
                                    estado TEXT);
"""

REJILLA = {"olvido": (0.95, 0.98, 0.99, 1.0), "freno": (100, 200, 400, 800), "base": (-0.15, -0.08, 0.0),
           "olvido_equipo": (0.7, 0.85, 0.95), "partidos_bajas": (3, 5, 8)}


def nombre(texto):
    """Mismo jugador escrito igual en los dos archivos."""
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", (texto or "").lower()))


def fila_snaps(x):
    return (int(x["season"]), int(x["week"]), h.EQUIPOS.get(x["team"], x["team"]), nombre(x["player"]),
            x["position"], float(x["offense_pct"] or 0), float(x["defense_pct"] or 0))


def fila_lesiones(x):
    return (int(x["season"]), int(x["week"]), h.EQUIPOS.get(x["team"], x["team"]), nombre(x["full_name"]),
            x["position"], x["report_status"])


ARCHIVOS = (("snaps", SNAPS, fila_snaps), ("lesiones", LESIONES, fila_lesiones))


def cargar(raiz, ahora, hablar=util.hablar, bajar=h.bajar_archivo):
    """0 = todo cargado; 1 = algo quedó pendiente. Las temporadas pasadas ya cargadas se saltan."""
    db = h.abrir(raiz)
    db.executescript(ESQUEMA)
    actual, pendientes = h.temporada_actual(ahora), []
    for anio in range(h.PRIMERA, actual + 1):
        for tabla, url, leer in ARCHIVOS:
            if anio < actual and db.execute("SELECT 1 FROM %s WHERE season=? LIMIT 1" % tabla, (anio,)).fetchone():
                continue
            ruta = Path(raiz) / "datos" / "cache_nfl" / ("%s_%d.csv" % (tabla, anio))
            try:
                hablar("%d: bajando %s..." % (anio, tabla))
                bajar(url.format(anio), ruta)
                with ruta.open(encoding="utf-8", newline="") as f:
                    filas = [leer(x) for x in csv.DictReader(f)]
                if not filas:
                    raise ValueError("el archivo llegó vacío")
                with db:  # reemplaza la temporada entera o no cambia nada
                    db.execute("DELETE FROM %s WHERE season=?" % tabla, (anio,))
                    db.executemany("INSERT INTO %s VALUES(%s)" % (tabla, ",".join("?" * len(filas[0]))), filas)
            except Exception as e:
                hablar("%d %s: NO se pudo (%s)" % (anio, tabla, str(e)[:120]))
                pendientes.append(anio)
            finally:
                if ruta.exists():
                    ruta.unlink()
    db.close()
    if pendientes:
        hablar("Quedaron cosas pendientes. Vuelve a correr Cargar_NFL.cmd.")
        return 1
    hablar("LISTO: lesiones y jugadores en campo cargados.")
    return 0


def datos(db):
    """(pases por partido y equipo, jugadas en campo, jugadores fuera). Vacío si no se han cargado."""
    db.executescript(ESQUEMA)
    pases, snaps, fuera = {}, {}, {}
    for g, t, q, s, n in db.execute(
            """SELECT game_id, posteam, passer_player_id, SUM(epa), COUNT(*) FROM jugadas
               WHERE play_type='pass' AND epa IS NOT NULL AND passer_player_id IS NOT NULL
                 AND COALESCE(qb_spike,0)=0 AND COALESCE(two_point_attempt,0)=0 GROUP BY 1,2,3"""):
        pases.setdefault((g, t), []).append((q, s, n))
    for s, w, t, j, pos, of, de in db.execute("SELECT * FROM snaps"):
        if pos != "QB":
            snaps.setdefault((s, w, t), {})[j] = (of, de)
    for s, w, t, j, pos, estado in db.execute("SELECT * FROM lesiones"):
        if estado in FUERA and pos != "QB":
            fuera.setdefault((s, w, t), set()).add(j)
    return pases, snaps, fuera


def variables(partidos, info, conf):
    """{partido: (QB, bajas ofensivas, bajas defensivas)}, cada una positiva si favorece al local."""
    pases, snaps, fuera = info
    jugador, equipo, campo, cola, salida = {}, {}, {}, [], {}

    def valor(q):
        epa, n = jugador.get(q, (0.0, 0.0))
        return (epa + conf["freno"] * conf["base"]) / (n + conf["freno"])

    def contar(antes_de):
        listos = sorted((x for x in cola if x[0] < antes_de), key=lambda x: x[:2])
        cola[:] = [x for x in cola if x[0] >= antes_de]
        for _, _, p in listos:
            for t in (p["home_team"], p["away_team"]):
                jugo = snaps.get((p["season"], p["week"], t))
                if jugo:
                    campo.setdefault(t, []).append(jugo)
                lanzadores = pases.get((p["game_id"], t))
                if not lanzadores:
                    continue
                uso = {q: n * conf["olvido_equipo"] for q, n in equipo.get(t, {}).items()}
                for q, epa, n in lanzadores:
                    a, b = jugador.get(q, (0.0, 0.0))
                    jugador[q] = (a * conf["olvido"] + epa, b * conf["olvido"] + n)
                    uso[q] = uso.get(q, 0) + n
                equipo[t] = uso

    for grupo in m.semanas(partidos):
        contar(min(p["gameday"] for p in grupo))
        for p in grupo:
            lados = []
            for t, titular in ((p["home_team"], p.get("home_qb_id")), (p["away_team"], p.get("away_qb_id"))):
                uso, cambio = equipo.get(t), 0.0
                if titular and uso:
                    cambio = valor(titular) - sum(valor(q) * n for q, n in uso.items()) / sum(uso.values())
                recientes = campo.get(t, [])[-conf["partidos_bajas"]:]
                of = de = 0.0
                for j in fuera.get((p["season"], p["week"], t), ()):
                    for jugo in recientes:
                        a, b = jugo.get(j, (0.0, 0.0))
                        of += a / len(recientes)
                        de += b / len(recientes)
                lados.append((cambio, of, de))
            (qh, oh, dh), (qa, oa, da) = lados
            salida[p["game_id"]] = (qh - qa, oa - oh, da - dh)
            if m.jugado(p):
                cola.append((p["gameday"], p["game_id"], p))
    return salida


def minimos_cuadrados(filas, objetivo):
    """Coeficientes b que mejor cumplen filas·b ≈ objetivo (eliminación de Gauss)."""
    n = len(filas[0])
    a = [[sum(f[i] * f[j] for f in filas) + (1e-9 if i == j else 0) for j in range(n)]
         + [sum(f[i] * y for f, y in zip(filas, objetivo))] for i in range(n)]
    for i in range(n):
        for k in range(i + 1, n):
            factor = a[k][i] / a[i][i]
            a[k] = [x - factor * z for x, z in zip(a[k], a[i])]
    b = [0.0] * n
    for i in reversed(range(n)):
        b[i] = (a[i][n] - sum(a[i][j] * b[j] for j in range(i + 1, n))) / a[i][i]
    return b


def ajustar(partidos, info, elo, temporadas, hablar=util.hablar):
    """Elige todo con las temporadas dadas, dejando fuera un año a la vez."""
    base = [p for p in partidos if p["season"] in temporadas and m.jugado(p)]
    resto = [p["home_score"] - p["away_score"] - elo[p["game_id"]] for p in base]
    mejor, vistas = None, {}
    todas = [dict(zip(REJILLA, v)) for v in itertools.product(*REJILLA.values())]
    for i, conf in enumerate(todas, 1):
        v = variables([p for p in partidos if p["season"] <= max(temporadas)], info, conf)
        filas = [v[p["game_id"]] for p in base]
        error = 0.0
        for anio in temporadas:
            entra = [k for k, p in enumerate(base) if p["season"] != anio]
            b = minimos_cuadrados([filas[k] for k in entra], [resto[k] for k in entra])
            error += sum(abs(resto[k] - sum(x * y for x, y in zip(b, filas[k])))
                         for k, p in enumerate(base) if p["season"] == anio)
        if mejor is None or error < mejor[0]:
            mejor = (error, conf, [round(x, 3) for x in minimos_cuadrados(filas, resto)])
        if i % 72 == 0:
            hablar("   %d de %d" % (i, len(todas)))
    return {"conf": mejor[1], "coef": mejor[2]}


def margen(elo, variables_partido, coef):
    return elo + sum(c * x for c, x in zip(coef, variables_partido))


if __name__ == "__main__":
    util.hablar("== NFL: lesiones y jugadores en campo ==")
    sys.exit(cargar(util.RAIZ, util.ahora_utc()))
