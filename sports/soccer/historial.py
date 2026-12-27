"""Soccer S1: carga el historial de las 11 ligas. Lo abre Cargar_SOCCER.cmd.

Queda en datos/soccer_historial.sqlite, aparte de las líneas guardadas (datos/soccer.sqlite). Nunca borra partidos:
los agrega o completa, así que correrlo dos veces no duplica y no se pierde la temporada cuando una fuente la quita.

Fuentes (de mayor a menor prioridad cuando no coinciden):
  open-matchday (temporada actual, con jugadores; uso no comercial y con crédito), football-data.co.uk (Liga MX y
  Argentina), ESPN (huecos de Liga MX y Argentina), Club-Football-Match-Data (xgabora) y openfootball.
Las diferencias de marcador entre fuentes quedan en la tabla `diferencias`. Los momios son los que publica la
fuente (decimales, históricos); si no vienen, se quedan vacíos.
"""
import csv
import io
import json
import os
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from core import util
from core.fuentes import Consulta
from sports.soccer import espn
from sports.soccer.equipos import canonico
from sports.soccer.ligas import LIGAS, temporada

OPEN = "https://raw.githubusercontent.com/oladeeayo/open-matchday/master/data/%s/%s_%s.csv"
XGABORA = "https://raw.githubusercontent.com/xgabora/Club-Football-Match-Data/main/data/Matches.csv"
OPENFOOTBALL = "https://raw.githubusercontent.com/openfootball/football.json/master/%s/%s.json"
FOOTBALL_DATA = "https://www.football-data.co.uk/new/%s.csv"
PRIORIDAD = {"open-matchday": 1, "football-data": 2, "espn": 3, "xgabora": 4, "openfootball": 5}
MARGEN_DIAS = 3  # las fuentes anotan la fecha en horarios distintos
ESPN_DESDE = date(2019, 7, 1)
VERSION_BASE = 2  # la 1 guardó fechas volteadas y nombres repetidos de México y Argentina

# columna aquí -> (open-matchday, Matches.csv)
ESTADISTICAS = {"tiros": ("shots", "Shots"), "puerta": ("target", "Target"), "faltas": ("fouls", "Fouls"),
                "esquinas": ("corners", "Corners"), "amarillas": ("yellow", "Yellow"), "rojas": ("red", "Red")}
LADOS = ("local", "visita")
DATOS = ["goles_local", "goles_visita", "ht_local", "ht_visita"]
DATOS += ["%s_%s" % (c, lado) for c in ESTADISTICAS for lado in LADOS]
DATOS += ["momio_local", "momio_empate", "momio_visita", "momio_over25", "momio_under25"]
JUGADOR = {"minutos": "minutes", "goles": "goals", "asistencias": "assists", "tiros": "shots", "puerta": "sot",
           "faltas": "fouls_committed", "recibidas": "fouls_suffered", "amarillas": "yellow", "rojas": "red",
           "autogoles": "own_goals", "atajadas": "saves", "recibidos": "goals_conceded",
           "tiros_enfrentados": "shots_faced"}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidos(liga TEXT, temporada INTEGER, fecha TEXT, local TEXT, visita TEXT, %s,
  prioridad INTEGER, fuentes TEXT, PRIMARY KEY(liga, fecha, local, visita));
CREATE TABLE IF NOT EXISTS jugadores(liga TEXT, temporada INTEGER, fecha TEXT, local TEXT, visita TEXT, equipo TEXT,
  player_id TEXT, nombre TEXT, posicion TEXT, titular INTEGER, %s,
  PRIMARY KEY(liga, fecha, local, visita, equipo, player_id));
CREATE TABLE IF NOT EXISTS diferencias(liga TEXT, fecha TEXT, local TEXT, visita TEXT, fuente_a TEXT, marcador_a TEXT,
  fuente_b TEXT, marcador_b TEXT, PRIMARY KEY(liga, fecha, local, visita, fuente_b));
CREATE TABLE IF NOT EXISTS comparados(liga TEXT, fecha TEXT, local TEXT, visita TEXT,
  PRIMARY KEY(liga, fecha, local, visita));
CREATE TABLE IF NOT EXISTS cargas(clave TEXT PRIMARY KEY, partidos INTEGER);
""" % (", ".join(c + (" REAL" if c.startswith("momio") else " INTEGER") for c in DATOS),
       ", ".join(c + " INTEGER" for c in JUGADOR))


def abrir(raiz):
    ruta = Path(raiz) / "datos" / "soccer_historial.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.exists():
        db = sqlite3.connect(str(ruta), timeout=20)
        version = db.execute("PRAGMA user_version").fetchone()[0]
        db.close()
        if version < VERSION_BASE:  # se aparta, no se borra; la carga la vuelve a armar
            ruta.replace(ruta.with_name("soccer_historial_viejo.sqlite"))
    db = sqlite3.connect(str(ruta), timeout=20)
    db.executescript(ESQUEMA)
    db.execute("PRAGMA user_version=%d" % VERSION_BASE)
    return db


def entero(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def decimal(x):
    try:
        n = float(x)
    except (TypeError, ValueError):
        return None
    return n if n > 1 else None


def bajar_texto(url):
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 (Duela)"}), timeout=90) as f:
        return f.read().decode("utf-8-sig", errors="replace")


def tabla_csv(texto, columnas, nombre):
    lector = csv.DictReader(io.StringIO(texto))
    faltan = [c for c in columnas if c not in (lector.fieldnames or [])]
    if faltan:
        raise ValueError("cambió el formato de %s, faltan: %s" % (nombre, ", ".join(faltan[:4])))
    return list(lector)


def partido(liga, fecha, local, visita, sin_pareja, **datos):
    """Partido ya con el nombre único de cada club. None si no trae fecha o equipos."""
    pais = LIGAS[liga][1]
    try:
        date.fromisoformat(fecha)
    except (TypeError, ValueError):
        return None
    if not local or not visita:
        return None
    nombres = []
    for x in (local, visita):
        nombre, conocido = canonico(pais, x)
        if not conocido:
            sin_pareja.add((liga, nombre))
        nombres.append(nombre)
    return dict({c: None for c in DATOS}, liga=liga, fecha=fecha, local=nombres[0], visita=nombres[1], **datos)


def leer_open(texto, liga, sin_pareja):
    columnas = ["date", "home", "away", "ft_home", "ft_away", "ht_home", "ht_away"]
    columnas += ["%s_%s" % (lado, v[0]) for v in ESTADISTICAS.values() for lado in ("home", "away")]
    salida = []
    for x in tabla_csv(texto, columnas, "results de open-matchday"):
        datos = {"goles_local": entero(x["ft_home"]), "goles_visita": entero(x["ft_away"]),
                 "ht_local": entero(x["ht_home"]), "ht_visita": entero(x["ht_away"])}
        for campo, (nombre, _) in ESTADISTICAS.items():
            datos[campo + "_local"] = entero(x["home_" + nombre])
            datos[campo + "_visita"] = entero(x["away_" + nombre])
        p = partido(liga, x["date"], x["home"], x["away"], sin_pareja, **datos)
        if p and p["goles_local"] is not None:
            p["original"] = (x["date"], x["home"], x["away"])
            salida.append(p)
    return salida


def leer_jugadores(texto):
    """{(fecha, local, visita) como los escribe la fuente: [filas]}."""
    columnas = ["date", "home", "away", "team", "player_id", "name", "position", "starter"] + list(JUGADOR.values())
    salida = {}
    for x in tabla_csv(texto, columnas, "players de open-matchday"):
        salida.setdefault((x["date"], x["home"], x["away"]), []).append(x)
    return salida


def voltear(fecha):
    """'2012-01-09' -> '2012-09-01'. Con día 13 o mayor no hay nada que voltear."""
    try:
        anio, mes, dia = fecha.split("-")
        return "%s-%s-%s" % (anio, dia, mes) if int(dia) <= 12 else fecha
    except ValueError:
        return fecha


def fin_de_semana(fechas):
    dias = []
    for f in fechas:
        try:
            dias.append(date.fromisoformat(f).weekday() >= 4)  # viernes a domingo
        except ValueError:
            continue
    return sum(dias) / len(dias) if dias else 0


def corregir_fechas(partidos):
    """En Matches.csv, México y Argentina traen día y mes volteados cuando el día es 12 o menor.
    Solo se corrige si se nota: volteadas caen mucho más en fin de semana. Si la fuente lo arregla, no se toca."""
    dudosas = [p["fecha"] for p in partidos if p["fecha"][8:] <= "12"]
    if fin_de_semana([voltear(f) for f in dudosas]) - fin_de_semana(dudosas) > 0.15:
        for p in partidos:
            p["fecha"] = voltear(p["fecha"])


def leer_xgabora(texto, sin_pareja):
    """{liga: partidos} de Matches.csv."""
    divisiones = {v[3]: k for k, v in LIGAS.items()}
    columnas = ["Division", "MatchDate", "HomeTeam", "AwayTeam", "FTHome", "FTAway", "HTHome", "HTAway", "OddHome",
                "OddDraw", "OddAway", "Over25", "Under25"]
    columnas += [lado + v[1] for v in ESTADISTICAS.values() for lado in ("Home", "Away")]
    salida = {k: [] for k in LIGAS}
    for x in tabla_csv(texto, columnas, "Matches.csv"):
        liga = divisiones.get(x["Division"])
        if not liga:
            continue
        datos = {"goles_local": entero(x["FTHome"]), "goles_visita": entero(x["FTAway"]),
                 "ht_local": entero(x["HTHome"]), "ht_visita": entero(x["HTAway"]),
                 "momio_local": decimal(x["OddHome"]), "momio_empate": decimal(x["OddDraw"]),
                 "momio_visita": decimal(x["OddAway"]), "momio_over25": decimal(x["Over25"]),
                 "momio_under25": decimal(x["Under25"])}
        for campo, (_, nombre) in ESTADISTICAS.items():
            datos[campo + "_local"] = entero(x["Home" + nombre])
            datos[campo + "_visita"] = entero(x["Away" + nombre])
        p = partido(liga, x["MatchDate"], x["HomeTeam"], x["AwayTeam"], sin_pareja, **datos)
        if p and p["goles_local"] is not None:
            salida[liga].append(p)
    for liga in ("MX", "ARG"):
        corregir_fechas(salida[liga])
    return salida


def leer_openfootball(datos, liga, sin_pareja):
    salida = []
    for x in datos.get("matches") or []:
        marcador = x.get("score")
        if isinstance(marcador, list):
            marcador = {"ft": marcador}
        ft, ht = (marcador or {}).get("ft"), (marcador or {}).get("ht")
        if not ft:
            continue  # todavía no se juega
        p = partido(liga, x.get("date"), x.get("team1"), x.get("team2"), sin_pareja, goles_local=ft[0],
                    goles_visita=ft[1], ht_local=ht[0] if ht else None, ht_visita=ht[1] if ht else None)
        if p:
            salida.append(p)
    return salida


def leer_football_data(texto, liga, sin_pareja):
    """Archivos new/MEX.csv y new/ARG.csv (marcador y momios de cierre promedio; sin descanso ni esquinas)."""
    salida = []
    for x in tabla_csv(texto, ["Date", "Home", "Away", "HG", "AG"], "football-data"):
        try:
            fecha = datetime.strptime(x["Date"], "%d/%m/%Y").date().isoformat()
        except ValueError:
            continue
        p = partido(liga, fecha, x["Home"], x["Away"], sin_pareja, goles_local=entero(x["HG"]),
                    goles_visita=entero(x["AG"]), momio_local=decimal(x.get("AvgCH")),
                    momio_empate=decimal(x.get("AvgCD")), momio_visita=decimal(x.get("AvgCA")))
        if p and p["goles_local"] is not None:
            salida.append(p)
    return salida


def buscar(db, liga, fecha, local, visita):
    """El partido ya guardado con los mismos equipos y fecha a pocos días."""
    d = date.fromisoformat(fecha)
    filas = db.execute("SELECT fecha FROM partidos WHERE liga=? AND local=? AND visita=? AND fecha BETWEEN ? AND ?",
                       (liga, local, visita, (d - timedelta(days=MARGEN_DIAS)).isoformat(),
                        (d + timedelta(days=MARGEN_DIAS)).isoformat())).fetchall()
    return min((f[0] for f in filas), key=lambda f: abs((date.fromisoformat(f) - d).days), default=None)


def guardar(db, partidos, fuente):
    """Agrega o completa. Lo que venga vacío nunca borra lo que ya había. Devuelve {original: fecha guardada}."""
    rango, fechas = PRIORIDAD[fuente], {}
    for p in partidos:
        clave = (p["liga"], p["local"], p["visita"])
        fecha = buscar(db, clave[0], p["fecha"], clave[1], clave[2])
        if fecha is None:
            fecha = p["fecha"]
            db.execute("INSERT INTO partidos(liga,temporada,fecha,local,visita,%s,prioridad,fuentes) VALUES(%s)"
                       % (",".join(DATOS), ",".join("?" * (len(DATOS) + 7))),
                       [clave[0], temporada(clave[0], fecha), fecha, clave[1], clave[2]] + [p[c] for c in DATOS]
                       + [rango, fuente])
        else:
            donde = " WHERE liga=? AND fecha=? AND local=? AND visita=?"
            llave = (clave[0], fecha, clave[1], clave[2])
            previo = db.execute("SELECT %s,prioridad,fuentes FROM partidos" % ",".join(DATOS) + donde, llave).fetchone()
            viejo, mejor, fuentes = dict(zip(DATOS, previo)), previo[-2], previo[-1].split(",")
            if fuente not in fuentes:
                fuentes.append(fuente)
            manda = rango <= mejor
            nuevo = [p[c] if p[c] is not None and (manda or viejo[c] is None) else viejo[c] for c in DATOS]
            a, b = (viejo["goles_local"], viejo["goles_visita"]), (p["goles_local"], p["goles_visita"])
            if None not in a + b and fuentes != [fuente]:
                db.execute("INSERT OR IGNORE INTO comparados VALUES(?,?,?,?)", llave)
                if a != b:
                    otra = next(f for f in fuentes if f != fuente)
                    db.execute("INSERT OR REPLACE INTO diferencias VALUES(?,?,?,?,?,?,?,?)",
                               llave + (otra, "%d-%d" % a, fuente, "%d-%d" % b))
            # open-matchday suma el tiempo extra; football-data da 90 minutos. Si trae menos goles, manda ese
            # marcador y las estadísticas de 120 minutos se dejan vacías.
            if (fuente == "football-data" and "open-matchday" in fuentes and None not in a + b and a != b
                    and b[0] <= a[0] and b[1] <= a[1]):
                final = dict(zip(DATOS, nuevo))
                final["goles_local"], final["goles_visita"] = b
                final.update({"%s_%s" % (c, lado): None for c in ESTADISTICAS for lado in LADOS})
                nuevo = [final[c] for c in DATOS]
            db.execute("UPDATE partidos SET %s,prioridad=?,fuentes=?%s" % (",".join(c + "=?" for c in DATOS), donde),
                       nuevo + [min(rango, mejor), ",".join(fuentes)] + list(llave))
        if "original" in p:
            fechas[p["original"]] = (p["liga"], fecha, p["local"], p["visita"])
    return fechas


def guardar_jugadores(db, liga, por_partido, fechas, sin_pareja):
    """Reemplaza los jugadores de cada partido (así una corrección de la fuente no deja renglones viejos)."""
    total = 0
    for original, filas in por_partido.items():
        llave = fechas.get(original)
        if not llave:
            continue
        db.execute("DELETE FROM jugadores WHERE liga=? AND fecha=? AND local=? AND visita=?", llave)
        for x in filas:
            equipo, conocido = canonico(LIGAS[liga][1], x["team"])
            if not conocido:
                sin_pareja.add((liga, equipo))
            fila = [liga, temporada(liga, llave[1]), llave[1], llave[2], llave[3], equipo,
                    x["player_id"] or x["name"], x["name"], x["position"], entero(x["starter"])]
            fila += [entero(x[c]) for c in JUGADOR.values()]
            db.execute("INSERT OR REPLACE INTO jugadores VALUES(%s)" % ",".join("?" * len(fila)), fila)
            total += 1
    return total


def archivos_openfootball(liga, ahora):
    """Temporadas desde 2024 (Argentina: por año natural)."""
    if liga == "ARG":
        return [str(a) for a in range(2025, ahora.year + 1)]
    actual = temporada(liga, ahora.date().isoformat())
    return ["%d-%02d" % (a, (a + 1) % 100) for a in range(2024, actual + 1)]


def meses(desde, hasta):
    d = date(desde.year, desde.month, 1)
    while d <= hasta:
        siguiente = date(d.year + d.month // 12, d.month % 12 + 1, 1)
        yield d, min(siguiente - timedelta(days=1), hasta)
        d = siguiente


def huecos_espn(db, liga, consulta, ahora, sin_pareja, hablar, desde=ESPN_DESDE):
    """Liga MX y Argentina mes por mes. Los meses viejos que ya respondieron no se vuelven a pedir."""
    hoy, fallas, total = ahora.date(), 0, 0
    for primero, ultimo in meses(desde, hoy - timedelta(days=1)):
        clave = "espn %s %s" % (liga, primero.strftime("%Y-%m"))
        if db.execute("SELECT 1 FROM cargas WHERE clave=?", (clave,)).fetchone():
            continue
        try:
            datos = consulta.pedir(espn.tablero(LIGAS[liga][5], primero), guardar=False)[0]
            partidos, raros = [], False
            for x in espn.leer_resultados(datos):
                # Un nombre desconocido duplicaría un partido que ya está: no se guarda hasta emparejarlo
                nuevos = [n for n in (x["local"], x["visita"]) if not canonico(LIGAS[liga][1], n)[1]]
                if nuevos:
                    sin_pareja.update((liga, n) for n in nuevos)
                    raros = True
                    continue
                p = partido(liga, x["fecha"], x["local"], x["visita"], sin_pareja, **x["datos"])
                if p:
                    partidos.append(p)
            with db:
                guardar(db, partidos, "espn")
                if ultimo < hoy - timedelta(days=30) and partidos and not raros:
                    db.execute("INSERT OR REPLACE INTO cargas VALUES(?,?)", (clave, len(partidos)))
            total, fallas = total + len(partidos), 0
        except Exception as e:
            fallas += 1
            if fallas >= 3 or getattr(e, "codigo", None) in (403, 429):
                hablar("SOCCER aviso: ESPN no respondió para %s (%s); quedan huecos." % (LIGAS[liga][0], str(e)[:80]))
                return total
    hablar("SOCCER %s: %d partidos leídos de ESPN." % (LIGAS[liga][0], total))
    return total


def cargar(raiz, ahora, hablar=util.hablar, bajar=bajar_texto, consulta=None):
    """0 = las fuentes principales respondieron para las 11 ligas; 1 = algo quedó pendiente."""
    db = abrir(raiz)
    consulta = consulta or Consulta(Path(raiz) / "datos" / "cache_soccer", pausa=0.7, espera=12)
    sin_pareja, fallas = set(), []

    def intentar(que, funcion, avisar=True):
        try:
            return funcion()
        except HTTPError as e:
            if avisar or e.code != 404:
                fallas.append("%s: error %s" % (que, e.code))
        except Exception as e:
            fallas.append("%s: %s" % (que, str(e)[:100]))
        return None

    try:
        hablar("SOCCER: bajando el historial largo (unos 45 MB)...")
        antiguo = intentar("Matches.csv", lambda: leer_xgabora(bajar(XGABORA), sin_pareja)) or {}
        for liga, (nombre, pais, carpeta, _, archivo, _) in LIGAS.items():
            hablar("SOCCER %s: cargando..." % nombre)
            # El año de la temporada actual sale en el nombre del archivo (2627 = 2026-27)
            actual = temporada("ENG1", ahora.date().isoformat()) % 100
            sufijo = "%02d%02d" % (actual, (actual + 1) % 100)
            texto = intentar(nombre + " (open-matchday)", lambda: bajar(OPEN % (carpeta, "results", sufijo)))
            recientes = intentar(nombre + " (open-matchday)", lambda: leer_open(texto, liga, sin_pareja)) if texto else []
            with db:
                fechas = guardar(db, recientes or [], "open-matchday")
            if fechas:
                jug = intentar(nombre + " (jugadores)",
                               lambda: leer_jugadores(bajar(OPEN % (carpeta, "players", sufijo))))
                if jug:
                    with db:
                        guardar_jugadores(db, liga, jug, fechas, sin_pareja)
            if liga in ("MX", "ARG"):
                url = FOOTBALL_DATA % pais
                try:
                    filas = leer_football_data(bajar(url), liga, sin_pareja)
                    with db:
                        guardar(db, filas, "football-data")
                    hablar("SOCCER %s: football-data SÍ respondió (%d partidos)." % (nombre, len(filas)))
                except Exception as e:
                    hablar("SOCCER %s: football-data NO respondió (%s)." % (nombre, str(e)[:80]))
                huecos_espn(db, liga, consulta, ahora, sin_pareja, hablar)
            with db:
                guardar(db, antiguo.get(liga, []), "xgabora")
            for anio in archivos_openfootball(liga, ahora):
                filas = intentar("%s openfootball %s" % (nombre, anio), lambda: leer_openfootball(
                    json.loads(bajar(OPENFOOTBALL % (anio, archivo))), liga, sin_pareja), avisar=False)
                if filas:
                    with db:
                        guardar(db, filas, "openfootball")
        resumen(db, hablar)
    finally:
        db.close()
    for liga, nombre in sorted(sin_pareja):
        hablar("SOCCER sin emparejar (%s): %s" % (LIGAS[liga][0], nombre))
    for f in dict.fromkeys(fallas):
        hablar("SOCCER aviso: " + f)
    if fallas:
        hablar("SOCCER: algo quedó pendiente. Vuelve a correr Cargar_SOCCER.cmd.")
        return 1
    hablar("SOCCER: LISTO. Copia las líneas que empiezan con SOCCER y mándalas.")
    return 0


def jugadores_del_dia(db, liga, fechas, sufijo, ahora, sin_pareja, bajar):
    """Los datos de jugador pesan más: se bajan una sola vez al día. Si fallan, los resultados ya quedaron."""
    clave, hoy = "jugadores:" + liga, ahora.date().toordinal()
    fila = db.execute("SELECT partidos FROM cargas WHERE clave=?", (clave,)).fetchone()
    if fila and fila[0] == hoy:
        return
    try:
        jug = leer_jugadores(bajar(OPEN % (LIGAS[liga][2], "players", sufijo)))
        with db:
            guardar_jugadores(db, liga, jug, fechas, sin_pareja)
            db.execute("INSERT OR REPLACE INTO cargas VALUES(?,?)", (clave, hoy))
    except Exception:
        pass  # se reintenta en la siguiente corrida


def al_dia(raiz, ahora, hablar=util.hablar, bajar=bajar_texto, consulta=None):
    """Solo los resultados recientes, para que la página no se atrase. Lo usa Actualizar.cmd (rápido).
    La primera carga sigue siendo de Cargar_SOCCER.cmd."""
    db = abrir(raiz)
    consulta = consulta or Consulta(Path(raiz) / "datos" / "cache_soccer", pausa=0.5, espera=8)
    sin_pareja, fallas = set(), 0
    try:
        actual = temporada("ENG1", ahora.date().isoformat()) % 100
        sufijo = "%02d%02d" % (actual, (actual + 1) % 100)
        for liga, v in LIGAS.items():
            try:
                filas = leer_open(bajar(OPEN % (v[2], "results", sufijo)), liga, sin_pareja)
                with db:
                    fechas = guardar(db, filas, "open-matchday")
                jugadores_del_dia(db, liga, fechas, sufijo, ahora, sin_pareja, bajar)
            except Exception:
                fallas += 1
            if liga in ("MX", "ARG"):
                huecos_espn(db, liga, consulta, ahora, sin_pareja, hablar, ahora.date() - timedelta(days=45))
    finally:
        db.close()
    if fallas:
        hablar("SOCCER aviso: %d ligas no trajeron resultados recientes; se usa lo que había." % fallas)
    return 1 if fallas else 0


def resumen(db, hablar):
    for liga, v in LIGAS.items():
        n, desde, hasta, esquinas, descanso = db.execute(
            "SELECT COUNT(*), MIN(fecha), MAX(fecha), COUNT(esquinas_local), COUNT(ht_local) FROM partidos "
            "WHERE liga=?", (liga,)).fetchone()
        jugadores = db.execute("SELECT COUNT(*) FROM jugadores WHERE liga=?", (liga,)).fetchone()[0]
        comparados = db.execute("SELECT COUNT(*) FROM comparados WHERE liga=?", (liga,)).fetchone()[0]
        distintos = db.execute("SELECT COUNT(DISTINCT fecha||local||visita) FROM diferencias WHERE liga=?",
                               (liga,)).fetchone()[0]
        hablar("SOCCER %s: %d partidos (%s a %s), %d con esquinas, %d con descanso, %d registros de jugador; "
               "marcadores comparados %d, distintos %d." % (v[0], n, desde, hasta, esquinas, descanso, jugadores,
                                                            comparados, distintos))
    for liga in ("MX", "ARG"):  # ejemplos de marcadores que no cuadran, para poder revisarlos
        for x in db.execute("SELECT fecha,local,visita,fuente_a,marcador_a,fuente_b,marcador_b FROM diferencias "
                            "WHERE liga=? ORDER BY fecha DESC LIMIT 5", (liga,)):
            hablar("SOCCER %s distinto: %s %s - %s: %s %s / %s %s" % ((LIGAS[liga][0],) + x))
    for liga in ("MX", "ARG"):  # huecos conocidos: que se vean
        n = db.execute("SELECT COUNT(*) FROM partidos WHERE liga=? AND temporada=2025", (liga,)).fetchone()[0]
        hablar("SOCCER %s: temporada %s, %d partidos guardados%s."
               % (LIGAS[liga][0], "2025-26" if liga == "MX" else "2025", n,
                  " (incompleta)" if n < 300 else ""))


if __name__ == "__main__":
    sys.exit((al_dia if "--al-dia" in sys.argv else cargar)(util.RAIZ, util.ahora_utc()))
