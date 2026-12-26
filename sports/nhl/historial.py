"""NHL H1: carga el historial (sportsdataverse, en GitHub). Lo abre Cargar_NHL.cmd.

Queda en datos/nhl_historial.sqlite, aparte de las líneas guardadas (datos/nhl.sqlite), porque esto se puede volver
a bajar y las líneas no. Las temporadas pasadas ya cargadas se saltan. La temporada lleva el año en que TERMINA
(2027 = 2026-27).

periodos: goles y tiros de cada periodo (1, 2, 3 y los de prórroga). Los penales NO cuentan como periodo: en
partidos.final viene "SO" y el marcador final ya trae el gol extra del ganador.
vacias: goles a portería vacía de cada partido, solo en los 3 periodos (ya van incluidos en periodos).
"""
import csv
import os
import sqlite3
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from core import util

BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
ARCHIVOS = {"calendario": ("nhl_schedules", "nhl_schedule"), "goles": ("nhl_scoring", "scoring"),
            "tiros": ("nhl_shots_by_period", "shots_by_period"), "patinadores": ("nhl_skater_boxscores", "skater_box"),
            "porteros": ("nhl_goalie_boxscores", "goalie_box")}
PRIMERA = 2011
# Franquicias que se mudaron o cambiaron de nombre: una sola clave para no empezar de cero
EQUIPOS = {"ATL": "WPG", "PHX": "UTA", "ARI": "UTA"}
TIPOS = ("R", "P")  # temporada regular y playoffs
VERSION = 2  # súbela si se guarda algo nuevo: las temporadas pasadas se vuelven a bajar una vez

PATINADOR = ("goals", "assists", "points", "shots_on_goal", "hits", "blocked_shots", "power_play_goals", "pim",
             "plus_minus", "shifts", "giveaways", "takeaways")
ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidos(game_id TEXT PRIMARY KEY, season INTEGER, tipo TEXT, fecha TEXT, inicio TEXT,
  local TEXT, visita TEXT, estado TEXT, goles_local INTEGER, goles_visita INTEGER, final TEXT, sede TEXT);
CREATE TABLE IF NOT EXISTS periodos(game_id TEXT, season INTEGER, periodo INTEGER, tipo TEXT, goles_local INTEGER,
  goles_visita INTEGER, tiros_local INTEGER, tiros_visita INTEGER, PRIMARY KEY(game_id, periodo));
CREATE TABLE IF NOT EXISTS patinadores(game_id TEXT, season INTEGER, fecha TEXT, player_id TEXT, nombre TEXT,
  equipo TEXT, rival TEXT, local INTEGER, posicion TEXT, segundos INTEGER, %s,
  PRIMARY KEY(game_id, player_id));
CREATE TABLE IF NOT EXISTS porteros(game_id TEXT, season INTEGER, fecha TEXT, player_id TEXT, nombre TEXT,
  equipo TEXT, rival TEXT, local INTEGER, titular INTEGER, segundos INTEGER, tiros INTEGER, atajadas INTEGER,
  goles INTEGER, decision TEXT, PRIMARY KEY(game_id, player_id));
CREATE TABLE IF NOT EXISTS vacias(game_id TEXT PRIMARY KEY, season INTEGER, local INTEGER, visita INTEGER);
CREATE TABLE IF NOT EXISTS cargas(season INTEGER PRIMARY KEY, partidos INTEGER, completa INTEGER);
""" % ", ".join(c + " INTEGER" for c in PATINADOR)


def abrir(raiz):
    ruta = Path(raiz) / "datos" / "nhl_historial.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(ruta), timeout=20)
    db.executescript(ESQUEMA)
    return db


def temporada_actual(ahora):
    return ahora.year + 1 if ahora.month >= 9 else ahora.year


def equipo(clave):
    return EQUIPOS.get(clave, clave)


def entero(texto):
    try:
        return int(float(texto))
    except (TypeError, ValueError):
        return None


def segundos(texto):
    """'16:05' -> 965."""
    try:
        m, s = str(texto).split(":")
        return int(m) * 60 + int(s)
    except ValueError:
        return None


def verdad(texto):
    return str(texto).strip().lower() == "true"


def filas_de(ruta, columnas):
    csv.field_size_limit(10 ** 7)
    with open(ruta, "r", encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        faltan = [c for c in columnas if c not in (lector.fieldnames or [])]
        if faltan:
            raise ValueError("cambió el formato de %s, faltan: %s" % (Path(ruta).name, ", ".join(faltan[:4])))
        return list(lector)


def cargar_temporada(db, anio, rutas):
    """Reemplaza la temporada completa en un solo paso. Devuelve (partidos jugados, sin periodos, no cuadran)."""
    calendario = filas_de(rutas["calendario"], ("game_id", "game_type", "game_date", "game_time", "home_team_abbr",
                                                "away_team_abbr", "home_score", "away_score", "game_state", "venue"))
    calendario = [x for x in calendario if x["game_type"] in TIPOS]
    if not calendario:
        raise ValueError("el calendario llegó vacío")
    goles = filas_de(rutas["goles"], ("game_id", "period_number", "period_type", "isHome", "goalModifier"))
    tiros = filas_de(rutas["tiros"], ("game_id", "period", "period_type", "home", "away"))
    patinadores = filas_de(rutas["patinadores"], ("game_id", "player_id", "player_name", "team_abbrev", "home_away",
                                                  "position", "toi", "game_date") + PATINADOR)
    porteros = filas_de(rutas["porteros"], ("game_id", "player_id", "player_name", "team_abbrev", "home_away", "toi",
                                            "starter", "shots_against", "saves", "goals_against", "decision"))

    partidos, periodos, penales, vacias = {}, {}, set(), {}
    for x in calendario:
        final = x["game_state"] in ("OFF", "FINAL")
        partidos[x["game_id"]] = [x["game_id"], anio, x["game_type"], x["game_date"], x["game_time"],
                                  equipo(x["home_team_abbr"]), equipo(x["away_team_abbr"]), "final" if final else "pre",
                                  entero(x["home_score"]) if final else None,
                                  entero(x["away_score"]) if final else None, None, x["venue"]]
    for x in goles:
        g, p = x["game_id"], entero(x["period_number"])
        if g not in partidos or p is None:
            continue
        if x["period_type"] == "SO":
            penales.add(g)
            continue
        marca = periodos.setdefault(g, {}).setdefault(p, [x["period_type"], 0, 0, None, None])
        marca[1 if verdad(x["isHome"]) else 2] += 1
        if p <= 3 and "empty-net" in x["goalModifier"]:
            vacias.setdefault(g, [0, 0])[0 if verdad(x["isHome"]) else 1] += 1
    for x in tiros:
        g, p = x["game_id"], entero(x["period"])
        if g not in partidos or p is None or x["period_type"] == "SO":
            continue
        marca = periodos.setdefault(g, {}).setdefault(p, [x["period_type"], 0, 0, None, None])
        marca[3], marca[4] = entero(x["home"]), entero(x["away"])

    jugados, sin_periodos, mal = 0, 0, 0
    filas_periodos, filas_vacias = [], []
    for g, p in partidos.items():
        if p[7] != "final" or p[8] is None:
            continue
        jugados += 1
        marcas = periodos.get(g, {})
        local, visita = sum(v[1] for v in marcas.values()), sum(v[2] for v in marcas.values())
        empate_y_uno = local == visita and abs(p[8] - p[9]) == 1 and min(p[8], p[9]) == local
        if not all(n in marcas for n in (1, 2, 3)):
            sin_periodos += 1
            continue
        if not ((local, visita) == (p[8], p[9]) or empate_y_uno):
            mal += 1
            continue  # sus periodos no son de fiar: no se guardan
        p[10] = "SO" if empate_y_uno or g in penales else "OT" if any(
            n > 3 and (v[1] or v[2]) for n, v in marcas.items()) else "REG"
        filas_vacias.append([g, anio] + vacias.get(g, [0, 0]))
        filas_periodos += [[g, anio, n, v[0], v[1], v[2], v[3], v[4]] for n, v in sorted(marcas.items())]

    def jugador(x):
        p = partidos.get(x["game_id"])
        if not p:
            return None
        casa = x["home_away"] == "home"
        return [x["game_id"], anio, p[3], x["player_id"], x["player_name"], equipo(x["team_abbrev"]),
                p[6] if casa else p[5], int(casa)]

    filas_patinadores, filas_porteros = [], []
    for x in patinadores:
        base = jugador(x)
        if base:
            filas_patinadores.append(base + [x["position"], segundos(x["toi"])] + [entero(x[c]) for c in PATINADOR])
    for x in porteros:
        base = jugador(x)
        if base:
            filas_porteros.append(base + [int(verdad(x["starter"])), segundos(x["toi"]), entero(x["shots_against"]),
                                          entero(x["saves"]), entero(x["goals_against"]), x["decision"]])
    if jugados and not filas_patinadores:
        raise ValueError("hay partidos jugados pero ningún jugador")

    with db:
        for tabla in ("partidos", "periodos", "patinadores", "porteros", "vacias"):
            db.execute("DELETE FROM %s WHERE season=?" % tabla, (anio,))
        for tabla, filas in (("partidos", list(partidos.values())), ("periodos", filas_periodos),
                             ("patinadores", filas_patinadores), ("porteros", filas_porteros),
                             ("vacias", filas_vacias)):
            if filas:
                db.executemany("INSERT OR REPLACE INTO %s VALUES(%s)" % (tabla, ",".join("?" * len(filas[0]))), filas)
    return jugados, sin_periodos, mal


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


def cargar(raiz, ahora, hablar=util.hablar, bajar=bajar_archivo, primera=PRIMERA):
    """0 = todo cargado; 1 = algo quedó pendiente."""
    db = abrir(raiz)
    pendientes = []
    try:
        actual = temporada_actual(ahora)
        for anio in range(primera, actual + 1):
            ya = db.execute("SELECT completa FROM cargas WHERE season=?", (anio,)).fetchone()
            if anio < actual and ya and ya[0] == VERSION:
                continue
            hablar("NHL %d-%02d: bajando..." % (anio - 1, anio % 100))
            carpeta = Path(raiz) / "datos" / "cache_nhl"
            rutas = {k: carpeta / ("%s_%d.csv" % (nombre, anio)) for k, (_, nombre) in ARCHIVOS.items()}
            try:
                for k, (etiqueta, nombre) in ARCHIVOS.items():
                    bajar(BASE + "%s/%s_%d.csv" % (etiqueta, nombre, anio), rutas[k])
                jugados, sin, mal = cargar_temporada(db, anio, rutas)
                with db:
                    db.execute("INSERT OR REPLACE INTO cargas VALUES(?,?,?)", (anio, jugados, VERSION if anio < actual else 0))
                hablar("   %d partidos jugados." % jugados)
                if sin or mal:
                    hablar("   sin datos por periodo: %d; marcador que no cuadra: %d." % (sin, mal))
            except Exception as e:
                pendientes.append(anio)
                hablar("   NO se pudo (%s)" % str(e)[:150])
            finally:
                for ruta in rutas.values():
                    if ruta.exists():
                        ruta.unlink()
        ultimo = db.execute("SELECT MAX(fecha) FROM partidos WHERE estado='final'").fetchone()[0]
    finally:
        db.close()
    if pendientes:
        hablar("Quedó pendiente: %s. Vuelve a correr Cargar_NHL.cmd." % ", ".join(map(str, pendientes)))
        return 1
    hablar("LISTO: historial de NHL cargado. Último partido: %s." % ultimo)
    return 0


if __name__ == "__main__":
    sys.exit(cargar(util.RAIZ, util.ahora_utc()))
