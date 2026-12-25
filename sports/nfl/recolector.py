"""NFL: guarda partidos y líneas ANTES de que empiecen (lo que no se guarda a tiempo se pierde).

Corre aparte de la NBA (lo llama Actualizar.cmd): si falla, la NBA sigue igual.
Fuentes gratis: ESPN (marcador y líneas, principal) y nflverse games.csv en GitHub (respaldo).
Todo queda en datos/nfl.sqlite. Las líneas guardadas no se pueden modificar ni borrar.
Spread: siempre visto desde el LOCAL (negativo = el local es favorito). Momios en formato americano.
"""
import csv
import io
import json
import os
import sqlite3
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

from core import util
from core.fuentes import Consulta, ErrorFuente

ESPN = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates="
NFLVERSE = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
DIAS_ADELANTE = 8
LIMITE_S = 150  # tope total: pasado este tiempo se corta para no retrasar a la NBA
NOMBRES = {"LA": "LAR", "WAS": "WSH"}  # nflverse -> abreviaturas de ESPN

CAMPOS = ("spread_local", "precio_spread_local", "precio_spread_visita", "total", "precio_over", "precio_under",
          "ml_local", "ml_visita", "apertura_spread", "apertura_total")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidos(id TEXT PRIMARY KEY, temporada INTEGER, tipo TEXT, semana INTEGER,
 inicio TEXT, local TEXT, visita TEXT, estado TEXT, pts_local INTEGER, pts_visita INTEGER, visto_antes TEXT);
CREATE TABLE IF NOT EXISTS lineas(partido TEXT, visto TEXT, fuente TEXT, casa TEXT, spread_local REAL,
 precio_spread_local INTEGER, precio_spread_visita INTEGER, total REAL, precio_over INTEGER, precio_under INTEGER,
 ml_local INTEGER, ml_visita INTEGER, apertura_spread REAL, apertura_total REAL, crudo TEXT,
 PRIMARY KEY(partido, fuente, visto));
CREATE TRIGGER IF NOT EXISTS lineas_fijas BEFORE UPDATE ON lineas BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS lineas_completas BEFORE DELETE ON lineas BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def abrir(raiz):
    ruta = Path(raiz) / "datos" / "nfl.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(ruta), timeout=20)
    db.executescript(ESQUEMA)
    return db


def numero(x):
    """'+7' -> 7.0, 'o41.5' -> 41.5, 'PK' -> 0.0; lo que no se entienda -> None (nunca se inventa)."""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return float(x)
    t = str(x or "").strip().upper()
    if t in ("PK", "PICK"):
        return 0.0
    try:
        return float(t.lstrip("OU"))
    except ValueError:
        return None


def momio(x):
    if str(x or "").strip().upper() == "EVEN":
        return 100
    n = numero(x)
    return int(n) if n is not None and abs(n) >= 100 else None


def fecha(texto):
    try:
        d = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else None


def horario_este(d):
    """Horas respecto a UTC en el este de EE. UU. (Windows no trae la tabla de zonas horarias)."""
    def domingo(mes, n):
        primero = datetime(d.year, mes, 1)
        return primero + timedelta(days=(6 - primero.weekday()) % 7 + 7 * (n - 1), hours=2)
    return -4 if domingo(3, 2) <= d < domingo(11, 1) else -5


def leer_linea_espn(odds):
    def toma(mercado, lado, momento, campo):
        try:
            return odds[mercado][lado][momento][campo]
        except (KeyError, TypeError):
            return None

    spread = numero(toma("pointSpread", "home", "close", "line"))
    total = numero(toma("total", "over", "close", "line"))
    return {
        "casa": (odds.get("provider") or {}).get("name"),
        "spread_local": spread if spread is not None else numero(odds.get("spread")),
        "precio_spread_local": momio(toma("pointSpread", "home", "close", "odds")),
        "precio_spread_visita": momio(toma("pointSpread", "away", "close", "odds")),
        "total": total if total is not None else numero(odds.get("overUnder")),
        "precio_over": momio(toma("total", "over", "close", "odds")),
        "precio_under": momio(toma("total", "under", "close", "odds")),
        "ml_local": momio(toma("moneyline", "home", "close", "odds")),
        "ml_visita": momio(toma("moneyline", "away", "close", "odds")),
        "apertura_spread": numero(toma("pointSpread", "home", "open", "line")),
        "apertura_total": numero(toma("total", "over", "open", "line")),
        "crudo": json.dumps(odds, sort_keys=True),  # por si ESPN cambia el formato: no se pierde nada
    }


def leer_espn(json_dia):
    """[(partido, línea o None)]. Un evento raro se salta, no detiene a los demás."""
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
                "tipo": {1: "PRE", 2: "REG", 3: "POST"}.get(temporada.get("type"), ""),
                "semana": (ev.get("week") or {}).get("number"), "inicio": ev["date"],
                "local": lados["home"]["team"]["abbreviation"], "visita": lados["away"]["team"]["abbreviation"],
                "estado": "final" if final else estado.get("state", "pre"),
                "pts_local": int(lados["home"].get("score") or 0) if final else None,
                "pts_visita": int(lados["away"].get("score") or 0) if final else None,
            }
            odds = (comp.get("odds") or [None])[0]
            salida.append((p, leer_linea_espn(odds) if odds else None))
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            continue
    return salida


def leer_nflverse(texto, ahora):
    """Partidos cercanos (dos semanas atrás a tres adelante) del archivo público."""
    salida = []
    for r in csv.DictReader(io.StringIO(texto)):
        try:
            local_et = datetime.strptime(r["gameday"] + " " + (r["gametime"] or "13:00"), "%Y-%m-%d %H:%M")
            inicio = (local_et - timedelta(hours=horario_este(local_et))).replace(tzinfo=timezone.utc)
            if not -14 <= (inicio - ahora).days <= 21:
                continue
            final = r["home_score"] not in ("", "NA")
            p = {
                "id": r.get("espn") or r["game_id"], "temporada": int(r["season"]),
                "tipo": "REG" if r["game_type"] == "REG" else "POST", "semana": int(r["week"]),
                "inicio": inicio.strftime("%Y-%m-%dT%H:%MZ"),
                "local": NOMBRES.get(r["home_team"], r["home_team"]),
                "visita": NOMBRES.get(r["away_team"], r["away_team"]),
                "estado": "final" if final else "pre",
                "pts_local": int(r["home_score"]) if final else None,
                "pts_visita": int(r["away_score"]) if final else None,
            }
            favorito = numero(r.get("spread_line"))  # en nflverse positivo = el local es favorito
            linea = {
                "casa": "nflverse",
                "spread_local": None if favorito is None else 0.0 - favorito,
                "precio_spread_local": momio(r.get("home_spread_odds")),
                "precio_spread_visita": momio(r.get("away_spread_odds")),
                "total": numero(r.get("total_line")),
                "precio_over": momio(r.get("over_odds")), "precio_under": momio(r.get("under_odds")),
                "ml_local": momio(r.get("home_moneyline")), "ml_visita": momio(r.get("away_moneyline")),
                "apertura_spread": None, "apertura_total": None,
                "crudo": json.dumps(r, sort_keys=True),
            }
            salida.append((p, linea))
        except (KeyError, ValueError, TypeError):
            continue
    return salida


def guardar(db, filas, fuente, ahora):
    """Devuelve cuántas líneas nuevas o cambiadas se guardaron."""
    nuevas = 0
    marca = ahora.isoformat(timespec="seconds")
    cols = ("id", "temporada", "tipo", "semana", "inicio", "local", "visita", "estado", "pts_local", "pts_visita")
    for p, linea in filas:
        previo = db.execute("SELECT estado FROM partidos WHERE id=?", (p["id"],)).fetchone()
        ya_final = previo and previo[0] == "final"
        if not previo:
            db.execute("INSERT INTO partidos(%s) VALUES(%s)" % (",".join(cols), ",".join("?" * len(cols))),
                       [p[c] for c in cols])
        elif not ya_final and (fuente == "ESPN" or p["estado"] == "final"):
            db.execute("UPDATE partidos SET %s WHERE id=?" % ",".join(c + "=?" for c in cols[1:]),
                       [p[c] for c in cols[1:]] + [p["id"]])
        inicio = fecha(p["inicio"])
        if ya_final or p["estado"] != "pre" or inicio is None or ahora >= inicio:
            continue  # nunca se guarda una línea de un partido que ya empezó
        db.execute("UPDATE partidos SET visto_antes=? WHERE id=?", (marca, p["id"]))
        if not linea or all(linea[c] is None for c in ("spread_local", "total", "ml_local")):
            continue
        ultima = db.execute("SELECT %s FROM lineas WHERE partido=? AND fuente=? ORDER BY visto DESC LIMIT 1"
                            % ",".join(CAMPOS), (p["id"], fuente)).fetchone()
        if ultima and list(ultima) == [linea[c] for c in CAMPOS]:
            continue
        todas = ("casa",) + CAMPOS + ("crudo",)
        cur = db.execute("INSERT OR IGNORE INTO lineas(partido,visto,fuente,%s) VALUES(%s)"
                         % (",".join(todas), ",".join("?" * (len(todas) + 3))),
                         [p["id"], marca, fuente] + [linea[c] for c in todas])
        nuevas += cur.rowcount
    db.commit()
    return nuevas


def bajar_texto(raiz, ahora, hablar):
    """El CSV público, guardado una hora para no bajarlo de más. Si la copia es vieja no se usa."""
    ruta = Path(raiz) / "datos" / "cache_nfl" / "games.csv"
    if ruta.exists() and time.time() - ruta.stat().st_mtime < 3600:
        return ruta.read_text(encoding="utf-8")
    req = Request(NFLVERSE, headers={"User-Agent": "Mozilla/5.0 (Duela)"})
    with urlopen(req, timeout=20) as f:
        texto = f.read().decode("utf-8")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return texto


def dias_a_pedir(db, ahora):
    """Desde ayer hasta ocho días adelante, más los días recientes que quedaron sin resultado."""
    hoy = (ahora + timedelta(hours=horario_este(ahora.replace(tzinfo=None)))).date()
    dias = {hoy + timedelta(days=n) for n in range(-1, DIAS_ADELANTE + 1)}
    for (inicio,) in db.execute("SELECT inicio FROM partidos WHERE estado<>'final'"):
        d = fecha(inicio)
        if d and 0 < (ahora - d).days <= 21:
            dias.add((d - timedelta(hours=5)).date())
    return sorted(dias, key=lambda d: (d < hoy, d))  # primero lo que viene


def recolectar(raiz, consulta, ahora, bajar_csv=bajar_texto, hablar=util.hablar):
    """0 = todo bien; 1 = no se pudo nada; 2 = solo funcionó una parte."""
    db = abrir(raiz)
    nuevas, errores, respondio, seguidos = 0, [], 0, 0
    for dia in dias_a_pedir(db, ahora):
        try:
            datos = consulta.pedir(ESPN + dia.strftime("%Y%m%d"), guardar=False)[0]
            nuevas += guardar(db, leer_espn(datos), "ESPN", ahora)
            respondio, seguidos = respondio + 1, 0
        except Exception as e:
            errores.append(str(e)[:100])
            seguidos += 1
            if seguidos >= 3 or getattr(e, "codigo", None) in (403, 429):
                break
    espn_ok = respondio > 0 and not errores
    try:
        filas = leer_nflverse(bajar_csv(raiz, ahora, hablar), ahora)
        if not filas:
            raise ValueError("el archivo no trae partidos cercanos")
        nuevas += guardar(db, filas, "nflverse", ahora)
        respaldo_ok = True
    except Exception as e:
        errores.append("nflverse: " + str(e)[:100])
        respaldo_ok = False

    proximos = []
    for fila in db.execute("SELECT id,inicio,visita,local FROM partidos WHERE estado='pre' ORDER BY inicio"):
        inicio = fecha(fila[1])
        if inicio and ahora < inicio < ahora + timedelta(days=DIAS_ADELANTE):
            proximos.append((inicio,) + fila)
    con_linea = 0
    for inicio, pid, _, visita, local in sorted(proximos):
        l = db.execute("SELECT spread_local,total FROM lineas WHERE partido=? ORDER BY fuente<>'ESPN', visto DESC "
                       "LIMIT 1", (pid,)).fetchone()
        con_linea += bool(l)
        texto = ("local %s, total %s" % ("?" if l[0] is None else "%+g" % l[0],
                                          "?" if l[1] is None else "%g" % l[1])) if l else "sin línea todavía"
        hablar("   %s  %s @ %s  (%s)" % (inicio.astimezone().strftime("%d/%m %H:%M"), visita, local, texto))
    db.close()
    hablar("NFL: %d partidos próximos, %d con línea, %d líneas nuevas guardadas." % (len(proximos), con_linea, nuevas))
    for e in list(dict.fromkeys(errores))[:3]:
        hablar("NFL aviso: " + e)
    if proximos and not con_linea:
        hablar("NFL aviso: hay partidos pero ninguna línea; puede que la fuente cambiara.")
        return 2 if (respondio or respaldo_ok) else 1
    if espn_ok and respaldo_ok:
        return 0
    if respondio or respaldo_ok:
        hablar("NFL: solo funcionó una de las fuentes.")
        return 2
    return 1


def principal(raiz=util.RAIZ):
    util.hablar("== NFL: guardando partidos y líneas (no afecta a la NBA) ==")
    reloj = threading.Timer(LIMITE_S, lambda: (util.hablar("NFL: tardó demasiado, se corta."), os._exit(1)))
    reloj.daemon = True
    reloj.start()
    try:
        consulta = Consulta(Path(raiz) / "datos" / "cache_nfl", pausa=1.0, espera=10)
        return recolectar(raiz, consulta, util.ahora_utc())
    except Exception as e:
        util.hablar("NFL: FALLÓ (" + str(e)[:200] + "). La NBA sigue normal.")
        return 1
    finally:
        reloj.cancel()


if __name__ == "__main__":
    sys.exit(principal())
