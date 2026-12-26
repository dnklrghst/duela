"""NHL H1: guarda partidos y líneas ANTES de que empiecen (lo que no se guarda a tiempo se pierde).

Corre aparte de la NBA y la NFL (lo llama Actualizar.cmd): si falla, ellas siguen igual.
Fuente gratis: ESPN (no es un servicio oficial). También intenta guardar el portero probable y los lesionados.
Todo queda en datos/nhl.sqlite. Las líneas guardadas no se pueden modificar ni borrar.
Puck line (spread): siempre visto desde el LOCAL (negativo = el local es favorito). Momios en formato americano.
"""
import json
import os
import sqlite3
import sys
import threading
from datetime import timedelta
from pathlib import Path

from core import util
from core.fuentes import Consulta
from sports.nfl.previas import leer_lesiones  # el formato de ESPN es el mismo en todos los deportes
from sports.nfl.recolector import fecha, horario_este, leer_linea_espn

BASE = "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/"
TABLERO = BASE + "scoreboard?dates="
LESIONES = BASE + "injuries"
DIAS_ADELANTE = 3
LIMITE_S = 90
NOMBRES = {"TB": "TBL", "LA": "LAK", "NJ": "NJD", "SJ": "SJS", "UTAH": "UTA"}  # ESPN -> clave de la NHL

CAMPOS = ("spread_local", "precio_spread_local", "precio_spread_visita", "total", "precio_over", "precio_under",
          "ml_local", "ml_visita", "apertura_spread", "apertura_total")
ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidos(id TEXT PRIMARY KEY, temporada INTEGER, tipo TEXT, inicio TEXT, local TEXT,
  visita TEXT, estado TEXT, goles_local INTEGER, goles_visita INTEGER, visto_antes TEXT);
CREATE TABLE IF NOT EXISTS lineas(partido TEXT, visto TEXT, casa TEXT, spread_local REAL,
  precio_spread_local INTEGER, precio_spread_visita INTEGER, total REAL, precio_over INTEGER, precio_under INTEGER,
  ml_local INTEGER, ml_visita INTEGER, apertura_spread REAL, apertura_total REAL, crudo TEXT,
  PRIMARY KEY(partido, visto));
CREATE TABLE IF NOT EXISTS previas(partido TEXT, visto TEXT, tipo TEXT, equipo TEXT, datos TEXT,
  PRIMARY KEY(partido, tipo, equipo, visto));
CREATE TRIGGER IF NOT EXISTS lineas_fijas BEFORE UPDATE ON lineas BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS lineas_completas BEFORE DELETE ON lineas BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
CREATE TRIGGER IF NOT EXISTS previas_fijas BEFORE UPDATE ON previas BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS previas_completas BEFORE DELETE ON previas BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def abrir(raiz):
    ruta = Path(raiz) / "datos" / "nhl.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(ruta), timeout=20)
    db.executescript(ESQUEMA)
    return db


def clave(abreviatura):
    return NOMBRES.get(abreviatura, abreviatura)


def porteros_probables(lados):
    """{equipo: [nombre, estado]} si ESPN lo manda; si no viene o cambia el formato, {}."""
    salida = {}
    for c in lados.values():
        try:
            x = c["probables"][0]
            estado = (x.get("status") or {})
            salida[clave(c["team"]["abbreviation"])] = [x["athlete"]["displayName"],
                                                        estado.get("name") or estado.get("type") or ""]
        except (KeyError, IndexError, TypeError, AttributeError):
            continue
    return salida


def leer_espn(json_dia):
    """[(partido, línea o None, porteros)]. Un evento raro se salta, no detiene a los demás."""
    salida = []
    for ev in json_dia.get("events") or []:
        try:
            comp = ev["competitions"][0]
            lados = {c["homeAway"]: c for c in comp["competitors"]}
            estado = (ev.get("status") or comp["status"])["type"]
            final = bool(estado.get("completed"))
            temporada = ev.get("season") or {}
            p = {
                "id": str(ev["id"]), "temporada": temporada.get("year"),
                "tipo": {1: "PRE", 2: "R", 3: "P"}.get(temporada.get("type"), ""), "inicio": ev["date"],
                "local": clave(lados["home"]["team"]["abbreviation"]),
                "visita": clave(lados["away"]["team"]["abbreviation"]),
                "estado": "final" if final else estado.get("state", "pre"),
                "goles_local": int(lados["home"].get("score") or 0) if final else None,
                "goles_visita": int(lados["away"].get("score") or 0) if final else None,
            }
            odds = (comp.get("odds") or [None])[0]
            salida.append((p, leer_linea_espn(odds) if odds else None, porteros_probables(lados)))
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            continue
    return salida


def previa(db, partido, tipo, equipo, datos, ahora):
    """Guarda solo si cambió respecto a lo último visto."""
    texto = json.dumps(datos, ensure_ascii=False)
    ultima = db.execute("SELECT datos FROM previas WHERE partido=? AND tipo=? AND equipo=? ORDER BY visto DESC LIMIT 1",
                        (partido, tipo, equipo)).fetchone()
    if not ultima or ultima[0] != texto:
        db.execute("INSERT OR IGNORE INTO previas VALUES(?,?,?,?,?)",
                   (partido, ahora.isoformat(timespec="seconds"), tipo, equipo, texto))


def guardar(db, filas, ahora):
    """Devuelve cuántas líneas nuevas o cambiadas se guardaron."""
    nuevas = 0
    marca = ahora.isoformat(timespec="seconds")
    cols = ("id", "temporada", "tipo", "inicio", "local", "visita", "estado", "goles_local", "goles_visita")
    for p, linea, porteros in filas:
        previo = db.execute("SELECT estado FROM partidos WHERE id=?", (p["id"],)).fetchone()
        ya_final = previo and previo[0] == "final"
        if not previo:
            db.execute("INSERT INTO partidos(%s) VALUES(%s)" % (",".join(cols), ",".join("?" * len(cols))),
                       [p[c] for c in cols])
        elif not ya_final:
            db.execute("UPDATE partidos SET %s WHERE id=?" % ",".join(c + "=?" for c in cols[1:]),
                       [p[c] for c in cols[1:]] + [p["id"]])
        inicio = fecha(p["inicio"])
        if ya_final or p["estado"] != "pre" or inicio is None or ahora >= inicio:
            continue  # nunca se guarda nada de un partido que ya empezó
        db.execute("UPDATE partidos SET visto_antes=? WHERE id=?", (marca, p["id"]))
        for equipo, datos in porteros.items():
            previa(db, p["id"], "portero", equipo, datos, ahora)
        if not linea or all(linea[c] is None for c in ("spread_local", "total", "ml_local")):
            continue
        ultima = db.execute("SELECT %s FROM lineas WHERE partido=? ORDER BY visto DESC LIMIT 1" % ",".join(CAMPOS),
                            (p["id"],)).fetchone()
        if ultima and list(ultima) == [linea[c] for c in CAMPOS]:
            continue
        todas = ("casa",) + CAMPOS + ("crudo",)
        cur = db.execute("INSERT OR IGNORE INTO lineas(partido,visto,%s) VALUES(%s)"
                         % (",".join(todas), ",".join("?" * (len(todas) + 2))),
                         [p["id"], marca] + [linea[c] for c in todas])
        nuevas += cur.rowcount
    db.commit()
    return nuevas


def proximos(db, ahora):
    salida = []
    for pid, texto, local, visita in db.execute("SELECT id,inicio,local,visita FROM partidos WHERE estado='pre'"):
        inicio = fecha(texto)
        if inicio and ahora < inicio < ahora + timedelta(days=DIAS_ADELANTE + 1):
            salida.append((pid, local, visita))
    return salida


def dias_a_pedir(db, ahora):
    """De ayer a tres días adelante (día del este de EE. UU.), más los recientes que quedaron sin resultado."""
    hoy = (ahora + timedelta(hours=horario_este(ahora.replace(tzinfo=None)))).date()
    dias = {hoy + timedelta(days=n) for n in range(-1, DIAS_ADELANTE + 1)}
    for (inicio,) in db.execute("SELECT inicio FROM partidos WHERE estado<>'final'"):
        d = fecha(inicio)
        if d and 0 < (ahora - d).days <= 10:
            dias.add((d - timedelta(hours=5)).date())
    return sorted(dias, key=lambda d: (d < hoy, d))  # primero lo que viene


def lesionados(db, consulta, ahora):
    """Cuántos equipos con partido próximo quedaron con lista de lesionados."""
    equipos = {clave(k): v for k, v in leer_lesiones(consulta.pedir(LESIONES, guardar=False)[0]).items()}
    if not equipos:
        raise ValueError("la lista llegó vacía o cambió de formato")
    vistos = 0
    for pid, local, visita in proximos(db, ahora):
        for eq in (local, visita):
            if eq in equipos:
                previa(db, pid, "bajas", eq, equipos[eq], ahora)
                vistos += 1
    db.commit()
    return vistos


def recolectar(raiz, consulta, ahora, hablar=util.hablar):
    """0 = todo bien; 1 = no se pudo nada; 2 = solo funcionó una parte."""
    db = abrir(raiz)
    nuevas, errores, respondio, seguidos = 0, [], 0, 0
    try:
        for dia in dias_a_pedir(db, ahora):
            try:
                datos = consulta.pedir(TABLERO + dia.strftime("%Y%m%d"), guardar=False)[0]
                nuevas += guardar(db, leer_espn(datos), ahora)
                respondio, seguidos = respondio + 1, 0
            except Exception as e:
                errores.append(str(e)[:100])
                seguidos += 1
                if seguidos >= 3 or getattr(e, "codigo", None) in (403, 429):
                    break
        viene = proximos(db, ahora)
        con_linea = sum(bool(db.execute("SELECT 1 FROM lineas WHERE partido=?", (x[0],)).fetchone()) for x in viene)
        porteros = sum(bool(db.execute("SELECT 1 FROM previas WHERE partido=? AND tipo='portero'", (x[0],)).fetchone())
                       for x in viene)
        hablar("NHL: %d partidos próximos, %d con línea, %d con portero probable, %d líneas nuevas guardadas."
               % (len(viene), con_linea, porteros, nuevas))
        if viene:
            try:  # los lesionados nunca deben impedir guardar las líneas
                hablar("NHL: lesionados guardados (%d equipo-partido)." % lesionados(db, consulta, ahora))
            except Exception as e:
                errores.append("lesionados: " + str(e)[:100])
    finally:
        db.close()
    for e in list(dict.fromkeys(errores))[:3]:
        hablar("NHL aviso: " + e)
    if not respondio:
        return 1
    if viene and not con_linea:
        hablar("NHL aviso: hay partidos pero ninguna línea; puede que aún no salgan o que la fuente cambiara.")
        return 2
    return 2 if errores else 0


def principal(raiz=util.RAIZ):
    util.hablar("== NHL: guardando partidos y líneas (no afecta a la NBA ni a la NFL) ==")
    reloj = threading.Timer(LIMITE_S, lambda: (util.hablar("NHL: tardó demasiado, se corta."), os._exit(1)))
    reloj.daemon = True
    reloj.start()
    try:
        return recolectar(raiz, Consulta(Path(raiz) / "datos" / "cache_nhl", pausa=0.7, espera=8), util.ahora_utc())
    except Exception as e:
        util.hablar("NHL: FALLÓ (" + str(e)[:200] + "). La NBA y la NFL siguen normal.")
        return 1
    finally:
        reloj.cancel()


if __name__ == "__main__":
    sys.exit(principal())
