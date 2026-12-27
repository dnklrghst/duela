"""Soccer S1: guarda líneas, alineaciones y bajas ANTES de cada partido (lo que no se guarda a tiempo se pierde).

Lo llama Actualizar.cmd aparte de los demás deportes: si falla, ellos siguen igual.
Todo queda en datos/soccer.sqlite. Lo guardado no se puede modificar ni borrar. Momios en formato americano;
hándicap visto desde el LOCAL. No hay líneas de esquinas en esta fuente.
"""
import json
import os
import sqlite3
import sys
import threading
import time
from datetime import timedelta
from pathlib import Path

from core import util
from core.fuentes import Consulta
from sports.nfl.recolector import fecha
from sports.soccer import espn
from sports.soccer.equipos import canonico
from sports.soccer.ligas import LIGAS

DIAS_ADELANTE = 7
HORAS_RESUMEN = 72  # de estos partidos se pide el detalle (alineaciones, bajas y línea si faltó)
TIEMPO_S = 200      # pasado esto ya no se piden más detalles
LIMITE_S = 300      # tope total

CAMPOS = ("handicap_local", "precio_handicap_local", "precio_handicap_visita", "total", "precio_over",
          "precio_under", "ml_local", "ml_empate", "ml_visita")
ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidos(id TEXT PRIMARY KEY, liga TEXT, inicio TEXT, local TEXT, visita TEXT,
  local_fuente TEXT, visita_fuente TEXT, estado TEXT, goles_local INTEGER, goles_visita INTEGER, visto_antes TEXT);
CREATE TABLE IF NOT EXISTS lineas(partido TEXT, visto TEXT, %s, crudo TEXT, PRIMARY KEY(partido, visto));
CREATE TABLE IF NOT EXISTS previas(partido TEXT, visto TEXT, tipo TEXT, equipo TEXT, datos TEXT,
  PRIMARY KEY(partido, tipo, equipo, visto));
CREATE TRIGGER IF NOT EXISTS lineas_fijas BEFORE UPDATE ON lineas BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS lineas_completas BEFORE DELETE ON lineas BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
CREATE TRIGGER IF NOT EXISTS previas_fijas BEFORE UPDATE ON previas BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS previas_completas BEFORE DELETE ON previas BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
""" % ", ".join(c + " REAL" for c in CAMPOS)


def abrir(raiz):
    ruta = Path(raiz) / "datos" / "soccer.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(ruta), timeout=20)
    db.executescript(ESQUEMA)
    return db


def guardar_partido(db, liga, ev, lados, estado, final, sin_pareja):
    """Devuelve el nombre ESPN -> nombre único de los dos equipos."""
    pais, nombres = LIGAS[liga][1], {}
    for lado in ("home", "away"):
        original = lados[lado]["team"]["displayName"]
        nombre, conocido = canonico(pais, original)
        if not conocido:
            sin_pareja.add((liga, original))
        nombres[original] = nombre
    local, visita = (lados[x]["team"]["displayName"] for x in ("home", "away"))
    goles = [espn.entero(lados[x].get("score")) if final else None for x in ("home", "away")]
    pid = str(ev["id"])
    db.execute("INSERT OR IGNORE INTO partidos(id) VALUES(?)", (pid,))
    db.execute("UPDATE partidos SET liga=?, inicio=?, local=?, visita=?, local_fuente=?, visita_fuente=?, estado=?, "
               "goles_local=?, goles_visita=? WHERE id=? AND (estado IS NULL OR estado<>'final')",
               (liga, ev["date"], nombres[local], nombres[visita], local, visita, "final" if final else estado,
                goles[0], goles[1], pid))
    return nombres


def antes_de_empezar(ev, estado, ahora):
    inicio = fecha(ev["date"])
    return estado == "pre" and inicio is not None and ahora < inicio


def guardar_linea(db, pid, linea, ahora):
    """1 si es nueva o cambió."""
    ultima = db.execute("SELECT %s FROM lineas WHERE partido=? ORDER BY visto DESC LIMIT 1" % ",".join(CAMPOS),
                        (pid,)).fetchone()
    if ultima and list(ultima) == [linea[c] for c in CAMPOS]:
        return 0
    todas = CAMPOS + ("crudo",)
    cur = db.execute("INSERT OR IGNORE INTO lineas(partido,visto,%s) VALUES(%s)"
                     % (",".join(todas), ",".join("?" * (len(todas) + 2))),
                     [pid, ahora.isoformat(timespec="seconds")] + [linea[c] for c in todas])
    return cur.rowcount


def previa(db, pid, tipo, equipo, datos, ahora):
    """Guarda solo si cambió respecto a lo último visto."""
    texto = json.dumps(datos, ensure_ascii=False)
    ultima = db.execute("SELECT datos FROM previas WHERE partido=? AND tipo=? AND equipo=? ORDER BY visto DESC LIMIT 1",
                        (pid, tipo, equipo)).fetchone()
    if not ultima or ultima[0] != texto:
        db.execute("INSERT OR IGNORE INTO previas VALUES(?,?,?,?,?)",
                   (pid, ahora.isoformat(timespec="seconds"), tipo, equipo, texto))


def calendario(consulta, clave, desde, hasta):
    """(partidos entre 'desde' y 'hasta', errores). Pide cada mes aparte: si uno falla, se usa el otro."""
    meses = sorted({(d.year, d.month): d for d in
                    (desde + timedelta(days=i) for i in range((hasta - desde).days + 1))}.items())
    eventos, fallas = {}, []
    for _, dia in meses:
        try:
            datos = consulta.pedir(espn.tablero(clave, dia), guardar=False)[0]
            if not isinstance(datos.get("events"), list):
                raise ValueError("cambió el formato del calendario")
        except Exception as e:
            fallas.append(e)
            continue
        for ev, comp, lados, estado, final in espn.eventos(datos):
            if desde.isoformat() <= str(ev["date"])[:10] <= hasta.isoformat():
                eventos[str(ev["id"])] = (ev, comp, lados, estado, final)
    return (None if len(fallas) == len(meses) else list(eventos.values())), fallas


def recolectar(raiz, consulta, ahora, hablar=util.hablar, reloj=time.monotonic):
    """0 = todo bien; 1 = no se pudo nada; 2 = solo funcionó una parte."""
    db = abrir(raiz)
    comienzo = reloj()

    def hora():  # la hora real avanza mientras se baja: un partido que ya empezó no se guarda
        return ahora + timedelta(seconds=reloj() - comienzo)

    errores, sin_pareja, respondieron, viene, nuevas = [], set(), set(), [], dict.fromkeys(LIGAS, 0)
    muestra = Path(raiz) / "datos" / "soccer_muestra_espn.json"
    bloqueada = False
    try:
        for liga, v in LIGAS.items():
            if bloqueada:
                break
            eventos, fallas = calendario(consulta, v[5], ahora.date() - timedelta(days=2),
                                         ahora.date() + timedelta(days=DIAS_ADELANTE))
            for e in fallas:
                errores.append("%s: %s" % (v[0], str(e)[:100]))
                bloqueada = bloqueada or getattr(e, "codigo", None) in (403, 429)
            if eventos is None:
                continue
            respondieron.add(liga)
            with db:
                for ev, comp, lados, estado, final in eventos:
                    nombres = guardar_partido(db, liga, ev, lados, estado, final, sin_pareja)
                    t = hora()
                    if not antes_de_empezar(ev, estado, t):
                        continue
                    pid = str(ev["id"])
                    db.execute("UPDATE partidos SET visto_antes=? WHERE id=?", (t.isoformat(timespec="seconds"), pid))
                    linea = espn.primera_linea(comp.get("odds"))
                    if linea:
                        nuevas[liga] += guardar_linea(db, pid, linea, t)
                    viene.append((fecha(ev["date"]), liga, pid, ev, estado, nombres, bool(linea)))

        # Detalle de cada partido cercano, primero los que empiezan antes
        sin_detalle, seguidos = 0, 0
        for inicio, liga, pid, ev, estado, nombres, con_linea in sorted(viene, key=lambda x: (x[0], x[2])):
            if inicio > ahora + timedelta(hours=HORAS_RESUMEN):
                continue
            if reloj() - comienzo > TIEMPO_S or seguidos >= 3 or bloqueada:
                sin_detalle += 1
                continue
            try:
                detalle = consulta.pedir(espn.resumen_url(LIGAS[liga][5], pid), guardar=False)[0]
                seguidos = 0
            except Exception as e:
                errores.append("detalle: " + str(e)[:100])
                seguidos += 1
                bloqueada = getattr(e, "codigo", None) in (403, 429)
                sin_detalle += 1
                continue
            t = hora()
            if not antes_de_empezar(ev, estado, t):
                continue
            with db:
                if not con_linea:
                    linea = espn.primera_linea(detalle.get("pickcenter") or detalle.get("odds"))
                    if linea:
                        nuevas[liga] += guardar_linea(db, pid, linea, t)
                for tipo, datos in (("alineacion", espn.leer_alineaciones(detalle)),
                                    ("bajas", espn.leer_bajas(detalle))):
                    for equipo, lista in datos.items():
                        previa(db, pid, tipo, nombres.get(equipo, equipo), lista, t)
            if not muestra.exists() or (detalle.get("rosters") and "starter" not in muestra.read_text(encoding="utf-8")):
                util.guardar_json(muestra, espn.sin_casas(detalle))  # para revisar el formato si algo no aparece

        for liga, v in LIGAS.items():
            if liga not in respondieron:
                hablar("SOCCER %s: la fuente no respondió." % v[0])
                continue
            ids = [x[2] for x in viene if x[1] == liga]

            def cuantos(sql):
                return sum(bool(db.execute(sql, (i,)).fetchone()) for i in ids)

            hablar("SOCCER %s: %d partidos próximos, %d con línea, %d con alineación, %d con bajas, %d líneas nuevas."
                   % (v[0], len(ids), cuantos("SELECT 1 FROM lineas WHERE partido=?"),
                      cuantos("SELECT 1 FROM previas WHERE partido=? AND tipo='alineacion'"),
                      cuantos("SELECT 1 FROM previas WHERE partido=? AND tipo='bajas'"), nuevas[liga]))
        hay_linea = any(db.execute("SELECT 1 FROM lineas WHERE partido=?", (x[2],)).fetchone() for x in viene)
    finally:
        db.close()
    if sin_detalle:
        hablar("SOCCER aviso: %d partidos quedaron sin detalle esta vez." % sin_detalle)
    for liga, nombre in sorted(sin_pareja):
        hablar("SOCCER sin emparejar (%s): %s" % (LIGAS[liga][0], nombre))
    for e in list(dict.fromkeys(errores))[:3]:
        hablar("SOCCER aviso: " + e)
    if not respondieron:
        return 1
    if viene and not hay_linea:
        hablar("SOCCER aviso: hay partidos pero ninguna línea; puede que aún no salgan o que la fuente cambiara.")
        return 2
    return 2 if errores or sin_detalle else 0


def principal(raiz=util.RAIZ):
    util.hablar("== SOCCER: guardando líneas y alineaciones (no afecta a los demás deportes) ==")
    reloj = threading.Timer(LIMITE_S, lambda: (util.hablar("SOCCER: tardó demasiado, se corta."), os._exit(1)))
    reloj.daemon = True
    reloj.start()
    try:
        return recolectar(raiz, Consulta(Path(raiz) / "datos" / "cache_soccer", pausa=0.5, espera=8), util.ahora_utc())
    except Exception as e:
        util.hablar("SOCCER: FALLÓ (" + str(e)[:200] + "). Los demás deportes siguen normal.")
        return 1
    finally:
        reloj.cancel()


if __name__ == "__main__":
    sys.exit(principal())
