"""NFL picks P1: estadísticas de cada jugador por partido, 2016 a hoy. Lo abre Cargar_NFL.cmd.

Quedan en datos/nfl_historial.sqlite (tabla `jugadores`; abreviaturas como ESPN). Se puede cortar y volver a
correr: las temporadas pasadas ya cargadas se saltan. Cada temporada se reemplaza completa o no se toca.
"""
import csv
import gzip
import sys
from pathlib import Path

from core import util
from sports.nfl import historial as h

URL = "https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_{}.csv.gz"
PRIMERA = 2016
TEXTO = ("player_id", "player_display_name", "position", "position_group", "season_type", "game_id", "team",
         "opponent_team")
NUMEROS = ("season", "week", "completions", "attempts", "passing_yards", "passing_tds", "passing_interceptions",
           "sacks_suffered", "passing_air_yards", "carries", "rushing_yards", "rushing_tds", "receptions", "targets",
           "receiving_yards", "receiving_tds", "receiving_air_yards", "special_teams_tds", "def_tds",
           "fumble_recovery_tds")
COLUMNAS = TEXTO + NUMEROS
OFENSIVOS = {"QB", "RB", "WR", "TE"}
ESQUEMA = """
CREATE TABLE IF NOT EXISTS jugadores(%s, PRIMARY KEY("game_id","player_id"));
CREATE TABLE IF NOT EXISTS jugadores_cargas(season INTEGER PRIMARY KEY, filas INTEGER, completa INTEGER);
""" % ",".join('"%s" %s' % (c, "INTEGER" if c in ("season", "week") else "REAL" if c in NUMEROS else "TEXT")
                for c in COLUMNAS)


def leer(ruta):
    """Filas de jugadores de ofensiva (o que hayan corrido, lanzado, recibido o anotado)."""
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        faltan = [c for c in COLUMNAS if c not in (lector.fieldnames or [])]
        if faltan:
            raise ValueError("cambió el formato, faltan columnas: " + ", ".join(faltan[:5]))
        filas = []
        for x in lector:
            fila = {c: (h.EQUIPOS.get(x[c], x[c]) if c in ("team", "opponent_team") else x[c]) for c in TEXTO}
            for c in NUMEROS:
                try:
                    fila[c] = float(x[c])
                except ValueError:
                    fila[c] = 0.0  # NA = no hizo nada de eso
            activo = any(fila[c] for c in ("attempts", "carries", "targets", "rushing_tds", "receiving_tds",
                                           "special_teams_tds", "def_tds", "fumble_recovery_tds"))
            if fila["player_id"] and fila["game_id"] and (activo or fila["position_group"] in OFENSIVOS):
                filas.append([fila[c] for c in COLUMNAS])
    if not filas:
        raise ValueError("el archivo no trae jugadores")
    return filas


def revisar(db, anio):
    """(partidos terminados sin jugadores, filas con equipos que no son de ese partido)."""
    faltan = db.execute("SELECT COUNT(*) FROM partidos p WHERE season=? AND home_score IS NOT NULL AND NOT EXISTS "
                        "(SELECT 1 FROM jugadores j WHERE j.game_id=p.game_id)", (anio,)).fetchone()[0]
    malas = db.execute(
        "SELECT COUNT(*) FROM jugadores j LEFT JOIN partidos p ON p.game_id=j.game_id WHERE j.season=? AND "
        "(p.game_id IS NULL OR j.team NOT IN (p.home_team,p.away_team) OR "
        "j.opponent_team NOT IN (p.home_team,p.away_team) OR j.team=j.opponent_team)", (anio,)).fetchone()[0]
    return faltan, malas


def cargar(raiz, ahora, hablar=util.hablar, bajar=h.bajar_archivo):
    """0 = todo cargado y cuadrando; 1 = algo quedó pendiente."""
    db = h.abrir(raiz)
    pendientes = []
    try:
        db.executescript(ESQUEMA)
        if not db.execute("SELECT 1 FROM partidos LIMIT 1").fetchone():
            hablar("Falta el historial de partidos. Corre Cargar_NFL.cmd.")
            return 1
        actual = h.temporada_actual(ahora)
        for anio in range(PRIMERA, actual + 1):
            ya = db.execute("SELECT completa FROM jugadores_cargas WHERE season=?", (anio,)).fetchone()
            if anio < actual and ya and ya[0]:
                hablar("Jugadores %d: ya estaba." % anio)
                continue
            ruta = Path(raiz) / "datos" / "cache_nfl" / ("jugadores_%d.csv.gz" % anio)
            try:
                hablar("Jugadores %d: bajando..." % anio)
                bajar(URL.format(anio), ruta)
                filas = leer(ruta)
                with db:
                    db.execute("DELETE FROM jugadores WHERE season=?", (anio,))
                    h.insertar(db, "jugadores", COLUMNAS, filas)
                    faltan, malas = revisar(db, anio)
                    db.execute("INSERT OR REPLACE INTO jugadores_cargas VALUES(?,?,?)",
                               (anio, len(filas), int(not faltan and not malas)))
                hablar("Jugadores %d: %d registros." % (anio, len(filas)))
                if faltan:
                    hablar("   faltan %d partidos (los recientes tardan en publicarse)." % faltan)
                if malas:
                    hablar("   OJO: %d registros no cuadran con la lista de partidos." % malas)
                if malas or (faltan and anio < actual):
                    pendientes.append(anio)
            except Exception as e:
                hablar("Jugadores %d: NO se pudo (%s)" % (anio, str(e)[:120]))
                pendientes.append(anio)
            finally:
                if ruta.exists():
                    ruta.unlink()
    finally:
        db.close()
    if pendientes:
        hablar("Quedó pendiente: %s. Vuelve a correr Cargar_NFL.cmd." % ", ".join(map(str, pendientes)))
        return 1
    hablar("LISTO: estadísticas de jugadores cargadas.")
    return 0


if __name__ == "__main__":
    util.hablar("== NFL: estadísticas de jugadores ==")
    sys.exit(cargar(util.RAIZ, util.ahora_utc()))
