"""NFL: carga el historial de nflverse. Lo abre Cargar_NFL.cmd.

Queda en datos/nfl_historial.sqlite, aparte de las líneas guardadas (datos/nfl.sqlite), porque esto se puede volver
a bajar y las líneas no. Se puede cortar y volver a correr: las temporadas pasadas ya cargadas se saltan.
Partidos: 1999 a hoy. Jugada por jugada: desde 2015.
"""
import csv
import gzip
import io
import os
import sqlite3
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from core import util
from sports.nfl import recolector as r

PBP = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{}.csv.gz"
PRIMERA = 2015
# Abreviaturas como las de ESPN; los equipos que se mudaron conservan una sola
EQUIPOS = {"LA": "LAR", "STL": "LAR", "WAS": "WSH", "OAK": "LV", "SD": "LAC", "JAC": "JAX"}

PARTIDOS = ("game_id", "season", "game_type", "week", "gameday", "gametime", "home_team", "away_team", "home_score",
            "away_score", "location", "overtime", "home_rest", "away_rest", "spread_line", "total_line",
            "home_moneyline", "away_moneyline", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds",
            "div_game", "roof", "surface", "temp", "wind", "home_qb_id", "away_qb_id", "home_qb_name", "away_qb_name",
            "home_coach", "away_coach", "stadium_id", "espn")
JUGADAS = ("game_id", "play_id", "season", "week", "season_type", "posteam", "defteam", "play_type", "qtr", "down",
           "yardline_100", "wp", "epa", "success", "pass", "rush", "qb_dropback", "qb_kneel", "qb_spike", "penalty",
           "special", "two_point_attempt", "passer_player_id", "passer_player_name")
# Marcador de cada cuarto (p5) para mitades y cuartos; "tramos" es el marcador acumulado que trae nflverse
ACUMULADO = ("total_home_score", "total_away_score")
PERIODOS = ("game_id", "season", "h1", "a1", "h2", "a2", "h3", "a3", "h4", "a4", "final_h", "final_a")

lista = lambda cols: ",".join('"%s"' % c for c in cols)
ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidos(%s, PRIMARY KEY("game_id"));
CREATE TABLE IF NOT EXISTS jugadas(%s, PRIMARY KEY("game_id","play_id"));
CREATE TABLE IF NOT EXISTS cargas(season INTEGER PRIMARY KEY, partidos INTEGER, jugadas INTEGER, completa INTEGER);
CREATE TABLE IF NOT EXISTS periodos(game_id TEXT PRIMARY KEY, season INTEGER, h1 INTEGER, a1 INTEGER, h2 INTEGER,
    a2 INTEGER, h3 INTEGER, a3 INTEGER, h4 INTEGER, a4 INTEGER, final_h INTEGER, final_a INTEGER);
CREATE TABLE IF NOT EXISTS periodos_cargas(season INTEGER PRIMARY KEY);
""" % (lista(PARTIDOS).replace('"season"', '"season" INTEGER'), lista(JUGADAS).replace('"season"', '"season" INTEGER'))

NUMEROS = {"week", "home_score", "away_score", "overtime", "home_rest", "away_rest", "spread_line", "total_line",
           "home_moneyline", "away_moneyline", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds",
           "div_game", "temp", "wind", "play_id", "qtr", "down", "yardline_100", "wp", "epa", "success", "pass", "rush",
           "qb_dropback", "qb_kneel", "qb_spike", "penalty", "special", "two_point_attempt"}
EQUIPO = {"home_team", "away_team", "posteam", "defteam"}


def valor(col, texto):
    if texto is None or texto in ("", "NA"):
        return None
    if col in NUMEROS:
        try:
            n = float(texto)
        except ValueError:
            return None
        return int(n) if n.is_integer() else n
    return EQUIPOS.get(texto, texto) if col in EQUIPO else texto


def abrir(raiz):
    ruta = Path(raiz) / "datos" / "nfl_historial.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(ruta), timeout=20)
    db.executescript(ESQUEMA)
    return db


def temporada_actual(ahora):
    """La temporada lleva el año en que empieza; los playoffs de enero y febrero siguen siendo de esa."""
    return ahora.year if ahora.month >= 3 else ahora.year - 1


def insertar(db, tabla, cols, filas):
    db.executemany("INSERT OR REPLACE INTO %s(%s) VALUES(%s)" % (tabla, lista(cols), ",".join("?" * len(cols))), filas)


def cargar_partidos(db, texto):
    filas = [[valor(c, x.get(c)) for c in PARTIDOS] for x in csv.DictReader(io.StringIO(texto))]
    if len(filas) < 1:
        raise ValueError("el archivo de partidos llegó vacío")
    for f in filas:
        f[PARTIDOS.index("season")] = int(f[PARTIDOS.index("season")])
    with db:
        insertar(db, "partidos", PARTIDOS, filas)
    return len(filas)


def bajar_archivo(url, destino):
    """Baja a un archivo temporal y lo renombra: nunca queda a medias con el nombre bueno."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 (Duela)"}), timeout=60) as f, tmp.open("wb") as s:
        while True:
            trozo = f.read(1 << 20)
            if not trozo:
                break
            s.write(trozo)
    os.replace(tmp, destino)


def por_cuarto(acumulado, final):
    """acumulado: {cuarto: (local, visita)} al terminar cada cuarto. None si falta un cuarto o no cuadra."""
    if None in final or not all(q in acumulado for q in (1, 2, 3, 4)):
        return None
    salida, antes = [], (0, 0)
    for q in (1, 2, 3, 4):
        h, a = acumulado[q]
        if h < antes[0] or a < antes[1] or h > final[0] or a > final[1]:
            return None
        salida += [h - antes[0], a - antes[1]]
        antes = (h, a)
    if max(acumulado) < 5 and antes != tuple(final):  # sin tiempo extra, el 4º cierra el partido
        return None
    return salida


def cargar_temporada(db, anio, ruta):
    """Reemplaza la temporada completa en un solo paso: si algo falla, queda como estaba."""
    csv.field_size_limit(10 ** 7)
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f, db:
        lector = csv.DictReader(f)
        faltan = [c for c in JUGADAS + ("home_score", "away_score") if c not in (lector.fieldnames or [])]
        if faltan:
            raise ValueError("cambió el formato, faltan columnas: " + ", ".join(faltan[:5]))
        db.execute("DELETE FROM jugadas WHERE season=?", (anio,))
        finales, acumulados = {}, {}
        hay_periodos = all(c in lector.fieldnames for c in ACUMULADO)

        def filas():
            for x in lector:
                finales[x["game_id"]] = (valor("home_score", x.get("home_score")), valor("away_score", x.get("away_score")))
                q, h, a = (valor("qtr", x.get("qtr")), valor("home_score", x.get(ACUMULADO[0])),
                           valor("away_score", x.get(ACUMULADO[1])))
                if hay_periodos and None not in (q, h, a):
                    cuartos = acumulados.setdefault(x["game_id"], {})
                    antes = cuartos.get(q, (0, 0))
                    cuartos[q] = (max(antes[0], h), max(antes[1], a))
                yield [anio if c == "season" else valor(c, x[c]) for c in JUGADAS]

        insertar(db, "jugadas", JUGADAS, filas())
        if not finales:
            raise ValueError("el archivo no trae jugadas")
        db.execute("DELETE FROM periodos WHERE season=?", (anio,))
        for g, final in finales.items():
            puntos = por_cuarto(acumulados.get(g, {}), final)
            if puntos:
                insertar(db, "periodos", PERIODOS, [[g, anio] + puntos + list(final)])
        db.execute("INSERT OR REPLACE INTO periodos_cargas VALUES(?)", (anio,))
    return finales


def revisar(db, anio, finales):
    """Compara con el archivo de partidos. Devuelve (partidos sin jugadas, marcadores distintos o partidos raros)."""
    esperados = {g: (a, b) for g, a, b in db.execute(
        "SELECT game_id,home_score,away_score FROM partidos WHERE season=? AND home_score IS NOT NULL", (anio,))}
    faltan = len(set(esperados) - set(finales))
    malos = sum(1 for g, marcador in finales.items() if g not in esperados or esperados[g] != marcador)
    return faltan, malos


def cargar(raiz, ahora, hablar=util.hablar, bajar_csv=r.bajar_texto, bajar=bajar_archivo):
    """0 = todo cargado y cuadrando; 1 = algo quedó pendiente."""
    db = abrir(raiz)
    try:
        hablar("Partidos desde 1999...")
        hablar("   %d partidos." % cargar_partidos(db, bajar_csv(raiz, ahora, hablar)))
    except Exception as e:
        hablar("No se pudo cargar la lista de partidos: " + str(e)[:120])
        db.close()
        return 1
    actual = temporada_actual(ahora)
    pendientes = []
    for anio in range(PRIMERA, actual + 1):
        lista_ya = db.execute("SELECT completa FROM cargas WHERE season=?", (anio,)).fetchone()
        con_periodos = db.execute("SELECT 1 FROM periodos_cargas WHERE season=?", (anio,)).fetchone()
        if anio < actual and lista_ya and lista_ya[0] and con_periodos:
            hablar("%d: ya estaba." % anio)
            continue
        ruta = Path(raiz) / "datos" / "cache_nfl" / ("pbp_%d.csv.gz" % anio)
        try:
            hablar("%d: bajando (unos 20 MB)..." % anio)
            bajar(PBP.format(anio), ruta)
            finales = cargar_temporada(db, anio, ruta)
            faltan, malos = revisar(db, anio, finales)
            jugadas = db.execute("SELECT COUNT(*) FROM jugadas WHERE season=?", (anio,)).fetchone()[0]
            with db:
                db.execute("INSERT OR REPLACE INTO cargas VALUES(?,?,?,?)",
                           (anio, len(finales), jugadas, int(not faltan and not malos)))
            hablar("%d: %d partidos, %d jugadas." % (anio, len(finales), jugadas))
            if faltan:
                hablar("   faltan las jugadas de %d partidos (los recientes tardan en publicarse)." % faltan)
            if malos:
                hablar("   OJO: %d partidos no cuadran con la lista de partidos." % malos)
            if malos or (faltan and anio < actual):
                pendientes.append(anio)
        except Exception as e:
            hablar("%d: NO se pudo (%s)" % (anio, str(e)[:120]))
            pendientes.append(anio)
        finally:
            if ruta.exists():
                ruta.unlink()
    db.close()
    if pendientes:
        hablar("Quedó pendiente: %s. Vuelve a correr Cargar_NFL.cmd." % ", ".join(map(str, pendientes)))
        return 1
    hablar("LISTO: historial de NFL cargado.")
    return 0


if __name__ == "__main__":
    util.hablar("== NFL: cargar historial (la primera vez baja unos 230 MB) ==")
    sys.exit(cargar(util.RAIZ, util.ahora_utc()))
