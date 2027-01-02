"""Carga de datos NBA: ESPN como fuente principal, calendario de la NBA como respaldo."""
import csv
import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from core.fuentes import ErrorFuente
from sports.nba import aprendizaje, contexto, equipos, estimado, oficial, periodos, picks, recomendar, ventaja, sin_el, posicion

ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
CDN = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS partidos(id TEXT PRIMARY KEY, dia TEXT, inicio TEXT, temporada INTEGER,
 tipo INTEGER, local TEXT, visita TEXT, pts_local INTEGER, pts_visita INTEGER,
 cuartos_local TEXT, cuartos_visita TEXT, estado TEXT, caja INTEGER DEFAULT 0, aviso TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS jugadores(partido TEXT, equipo TEXT, id TEXT, nombre TEXT, titular INTEGER,
 min REAL, pts INTEGER, reb INTEGER, ast INTEGER, triples INTEGER, PRIMARY KEY(partido, id));
CREATE TABLE IF NOT EXISTS dias(dia TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS lineas(partido TEXT, visto TEXT, detalle TEXT, spread REAL, total REAL,
 PRIMARY KEY(partido, detalle, total));
CREATE TABLE IF NOT EXISTS periodos(partido TEXT, equipo TEXT, periodo INTEGER, pts INTEGER, tiros INTEGER,
 libres INTEGER, perdidas INTEGER, reb_of INTEGER, PRIMARY KEY(partido, equipo, periodo));
CREATE TABLE IF NOT EXISTS minutos(partido TEXT, id TEXT, periodo INTEGER, segundos REAL,
 PRIMARY KEY(partido, id, periodo));
CREATE TABLE IF NOT EXISTS proyecciones(partido TEXT, creado TEXT, datos TEXT, PRIMARY KEY(partido, creado));
CREATE TABLE IF NOT EXISTS tiros(partido TEXT, id TEXT, fgm INTEGER, fga INTEGER, tpa INTEGER, ftm INTEGER,
 fta INTEGER, PRIMARY KEY(partido, id));
CREATE TABLE IF NOT EXISTS candidatos(partido TEXT, creado TEXT, datos TEXT, PRIMARY KEY(partido, creado));
CREATE TABLE IF NOT EXISTS plantillas(equipo TEXT, id TEXT, nombre TEXT, posicion TEXT, PRIMARY KEY(equipo, id));
CREATE TABLE IF NOT EXISTS equipo_partido(partido TEXT, equipo TEXT, fgm INTEGER, fga INTEGER, tpm INTEGER, tpa INTEGER,
 fta INTEGER, reb INTEGER, oreb INTEGER, ast INTEGER, tov INTEGER, stl INTEGER, blk INTEGER, PRIMARY KEY(partido, equipo));
"""


def abrir(raiz):
    ruta = Path(raiz) / "datos" / "nba.sqlite"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(ruta))
    db.executescript(ESQUEMA)
    if "detalle" not in [r[1] for r in db.execute("PRAGMA table_info(partidos)")]:
        db.execute("ALTER TABLE partidos ADD COLUMN detalle INTEGER DEFAULT 0")
    return db


def hoy_nba(ahora):
    """Día de la jornada. Cambia hacia las 4 a.m. del este (3 a.m. en CDMX), no a medianoche."""
    return (ahora - timedelta(hours=9)).date()


def temporada_de(dia):
    return dia.year + 1 if dia.month >= 9 else dia.year


def evento_completo(ev):
    """Descarta eventos raros (exhibiciones, equipos por definir) a los que les faltan datos."""
    try:
        lados = {c["homeAway"]: c for c in ev["competitions"][0]["competitors"]}
        estado = ev.get("status") or ev["competitions"][0]["status"]
        return bool(ev["id"] and estado["type"] and lados["home"]["team"]["abbreviation"]
                    and lados["away"]["team"]["abbreviation"])
    except (KeyError, IndexError, TypeError):
        return False


def leer_marcador(json_dia, dia):
    salida = []
    for ev in filter(evento_completo, json_dia.get("events", [])):
        comp = ev["competitions"][0]
        lados = {c["homeAway"]: c for c in comp["competitors"]}
        loc, vis = lados["home"], lados["away"]
        estado = ev.get("status", comp.get("status", {}))["type"]
        final = bool(estado.get("completed"))

        def cuartos(c):
            return ",".join(str(int(x["value"])) for x in c.get("linescores", []) if "value" in x)

        odds = (comp.get("odds") or [None])[0] or {}
        salida.append({
            "id": str(ev["id"]), "dia": dia.isoformat(), "inicio": ev.get("date", ""),
            "temporada": ev.get("season", {}).get("year") or temporada_de(dia),
            "tipo": ev.get("season", {}).get("type", 2),
            "local": loc["team"]["abbreviation"], "visita": vis["team"]["abbreviation"],
            "local_nombre": loc["team"].get("displayName", ""),
            "visita_nombre": vis["team"].get("displayName", ""),
            "pts_local": int(loc.get("score") or 0) if final else None,
            "pts_visita": int(vis.get("score") or 0) if final else None,
            "cuartos_local": cuartos(loc) if final else "",
            "cuartos_visita": cuartos(vis) if final else "",
            "estado": "final" if final else estado.get("state", "pre"),
            "linea": {"detalle": odds.get("details"), "spread": odds.get("spread"),
                      "total": odds.get("overUnder")} if odds.get("details") else None,
        })
    return salida


def validar(p):
    """Los cuartos (y prórrogas) deben sumar el marcador."""
    if p["estado"] != "final":
        return ""
    for lado in ("local", "visita"):
        q = [int(x) for x in p["cuartos_" + lado].split(",") if x]
        if len(q) < 4 or sum(q) != p["pts_" + lado]:
            return "cuartos no suman el marcador"
    return ""


def guardar_partidos(db, partidos, ahora):
    cols = "id dia inicio temporada tipo local visita pts_local pts_visita cuartos_local cuartos_visita estado".split()
    for p in partidos:
        db.execute("INSERT INTO partidos(%s,aviso) VALUES(%s) ON CONFLICT(id) DO UPDATE SET %s" % (
            ",".join(cols), ",".join("?" * (len(cols) + 1)),
            ",".join("%s=excluded.%s" % (c, c) for c in cols[1:] + ["aviso"])),
            [p[c] for c in cols] + [validar(p)])
        l = p["linea"]
        if l and p["estado"] == "pre":
            db.execute("INSERT OR IGNORE INTO lineas VALUES(?,?,?,?,?)",
                       (p["id"], ahora.isoformat(timespec="seconds"), l["detalle"], l["spread"], l["total"]))


def leer_caja(resumen):
    filas = []
    for eq in resumen.get("boxscore", {}).get("players", []):
        abrev = eq["team"]["abbreviation"]
        bloque = eq["statistics"][0]
        nombres = bloque.get("keys") or bloque.get("names")
        for a in bloque.get("athletes", []):
            st = dict(zip(nombres, a.get("stats") or []))

            def num(*claves):
                for c in claves:
                    if c in st:
                        try:
                            return float(str(st[c]).split("-")[0])
                        except ValueError:
                            return 0
                return 0

            filas.append((abrev, str(a["athlete"]["id"]), a["athlete"]["displayName"], int(bool(a.get("starter"))),
                          num("minutes", "MIN"), int(num("points", "PTS")), int(num("rebounds", "REB")),
                          int(num("assists", "AST")),
                          int(num("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "3PT"))))
    return filas


def leer_tiros(resumen):
    """(id, fgm, fga, triples intentados, libres anotados, libres intentados)."""
    filas = []
    for eq in resumen.get("boxscore", {}).get("players", []):
        bloque = eq["statistics"][0]
        nombres = bloque.get("keys") or bloque.get("names")
        for a in bloque.get("athletes", []):
            st = dict(zip(nombres, a.get("stats") or []))

            def par(*claves):
                for c in claves:
                    x = str(st.get(c, "")).split("-")
                    if len(x) == 2 and x[0].isdigit() and x[1].isdigit():
                        return int(x[0]), int(x[1])
                return 0, 0

            fg = par("fieldGoalsMade-fieldGoalsAttempted", "FG")
            tp = par("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "3PT")
            ft = par("freeThrowsMade-freeThrowsAttempted", "FT")
            filas.append((str(a["athlete"]["id"]), fg[0], fg[1], tp[1], ft[0], ft[1]))
    return filas


def cargar_cajas(db, consulta, limite):
    pendientes = db.execute("SELECT id,local,visita,pts_local,pts_visita FROM partidos WHERE estado='final' "
                            "AND (caja=0 OR detalle=0 OR id NOT IN (SELECT partido FROM tiros)) AND tipo IN (2,3,5) ORDER BY dia DESC LIMIT ?", (limite,)).fetchall()
    hechas = 0
    for pid, loc, vis, pl, pv in pendientes:
        try:
            resumen = consulta.pedir(ESPN + "summary?event=" + pid, guardar=False)[0]
            filas = leer_caja(resumen)
        except ErrorFuente as e:
            if e.codigo in (403, 429):
                break
            continue
        except (KeyError, IndexError, TypeError, ValueError):
            db.execute("UPDATE partidos SET aviso='caja ilegible' WHERE id=?", (pid,))
            db.execute("UPDATE partidos SET detalle=2 WHERE id=?", (pid,))
            continue
        if not filas:
            continue
        guardar_periodos(db, pid, resumen)
        estimado.guardar(db, estimado.leer_resumen(pid, resumen))
        db.executemany("INSERT OR REPLACE INTO tiros VALUES(?,?,?,?,?,?,?)", [(pid,) + f for f in leer_tiros(resumen)])
        db.execute("DELETE FROM jugadores WHERE partido=?", (pid,))
        db.executemany("INSERT OR REPLACE INTO jugadores VALUES(?,?,?,?,?,?,?,?,?,?)",
                       [(pid,) + f for f in filas])
        suma = {t: sum(f[5] for f in filas if f[0] == t) for t in (loc, vis)}
        cuadra = suma[loc] == pl and suma[vis] == pv
        db.execute("UPDATE partidos SET caja=1, aviso=CASE WHEN ? THEN aviso ELSE 'los puntos de la caja no cuadran' END "
                   "WHERE id=?", (cuadra, pid))
        db.commit()
        hechas += 1
    return hechas


def guardar_periodos(db, pid, resumen):
    """detalle: 1 = con datos por periodo, 2 = ESPN no trae la jugada por jugada."""
    try:
        equipos, segundos = periodos.leer_periodos(resumen)
    except (KeyError, IndexError, TypeError, ValueError):
        equipos, segundos = [], {}
    db.executemany("INSERT OR REPLACE INTO periodos VALUES(?,?,?,?,?,?,?,?)", [(pid,) + f for f in equipos])
    db.executemany("INSERT OR REPLACE INTO minutos VALUES(?,?,?,?)",
                   [(pid, j, p, s) for (j, p), s in segundos.items()])
    db.execute("UPDATE partidos SET detalle=? WHERE id=?", (1 if equipos else 2, pid))


def cargar_plantillas(db, consulta):
    """Los 30 equipos; se renueva una vez al día. Devuelve cuántos respondieron."""
    bien = 0
    for n in range(1, 31):
        try:
            d = consulta.pedir(ESPN + "teams/%d/roster" % n, 86400)[0]
            equipo = d["team"]["abbreviation"]
            filas = [(equipo, str(a["id"]), a["displayName"], (a.get("position") or {}).get("abbreviation", ""))
                     for a in d["athletes"]]
        except ErrorFuente as e:
            if e.codigo in (403, 429):
                break
            continue
        except (KeyError, TypeError):
            continue
        db.execute("DELETE FROM plantillas WHERE equipo=?", (equipo,))
        db.executemany("INSERT OR REPLACE INTO plantillas VALUES(?,?,?,?)", filas)
        bien += 1
    db.commit()
    return bien


def en_dos_equipos(db):
    """Aviso por cada jugador que ESPN lista en más de una plantilla (traspaso a medio registrar)."""
    return ["%s aparece en dos plantillas (%s): revisa a mano." % (nombre, " y ".join(sorted(equipos.split(","))))
            for nombre, equipos in db.execute(
                "SELECT MAX(nombre), GROUP_CONCAT(equipo) FROM plantillas GROUP BY id HAVING COUNT(*)>1 ORDER BY 1")]


def con_plantilla(db, equipo, lista):
    """Iguala cada baja con el nombre de la plantilla. Devuelve (lista, nombres dudosos).
    Si el PDF trae un nombre cortado ("Shai Alexander"), se usa el jugador que coincide en nombre y final del apellido.
    Sin esto, la baja no se descuenta y nadie se entera."""
    from sports.nba.proyeccion import clave
    plantilla = {clave(n): n for n, in db.execute("SELECT nombre FROM plantillas WHERE equipo=?", (equipo,))}
    salida, dudosos = [], []
    for x in lista:
        k = clave(x["jugador"])
        if k not in plantilla:
            nombre, _, apellido = k.partition(" ")
            iguales = []
            for otra, real in plantilla.items():
                suyo, _, resto = otra.partition(" ")
                if suyo == nombre and apellido and (resto.endswith(" " + apellido) or resto.endswith("-" + apellido)):
                    iguales.append(real)
            if len(iguales) == 1:
                x = dict(x, jugador=iguales[0])
            elif any(otra.split()[0] == nombre and set(apellido.replace("-", " ").split())
                     & set(otra.replace("-", " ").split()[1:]) for otra in plantilla):
                dudosos.append(x["jugador"])
        salida.append(x)
    return salida, dudosos


def reporte_oficial(ahora, jornada, fuentes, bajar=oficial.bajar_reporte, leer=oficial.leer_pdf):
    """{equipo: lista o None} del reporte oficial para la jornada."""
    nombre_fuente = "Reporte oficial NBA (PDF)"
    contenido, nombre = bajar(ahora)
    if contenido is None:
        fuentes.append({"nombre": nombre_fuente, "estado": "falló", "detalle": nombre})
        return {}
    try:
        equipos = leer(contenido).get(jornada.isoformat(), {})
    except Exception as e:  # un PDF raro nunca debe detener la actualización
        fuentes.append({"nombre": nombre_fuente, "estado": "no se pudo leer", "detalle": str(e)[:80]})
        return {}
    fuentes.append({"nombre": nombre_fuente, "estado": "ok" if equipos else "sin equipos de esta jornada",
                    "detalle": nombre})
    return equipos


def margen_mercado(linea, local, visita):
    """Ventaja del local según la línea ("LAL -3.5" = LAL favorito por 3.5)."""
    if not linea or not linea.get("detalle"):
        return None
    partes = linea["detalle"].split()
    if partes[0].upper() in ("EVEN", "PK"):
        return 0.0
    try:
        puntos = -float(partes[-1])
    except ValueError:
        return None
    return puntos if partes[0] == local else -puntos if partes[0] == visita else None


def proyectar(db, partidos, pagina, jornada, ahora, avisos, cfg_picks=None):
    """Proyecta lo que no ha empezado y guarda cada versión. Lo empezado muestra la última guardada."""
    proyector = None
    if any(p["estado"] == "pre" for p in partidos):
        try:
            from sports.nba.proyeccion import Proyector
            proyector = Proyector(db, jornada)
        except Exception as e:  # nunca debe impedir que se publiquen los datos
            avisos.append("Sin proyecciones: " + str(e)[:120])
    hist = rivales = None
    if proyector:
        try:  # los picks nunca deben impedir la proyección del partido
            hist = picks.historial(db, jornada)
            rivales = picks.factores_rival(hist)
            if not hist:
                avisos.append("Sin picks: faltan los tiros por jugador; ejecuta Cargar_historial.cmd.")
        except Exception as e:
            avisos.append("Sin picks: " + str(e)[:100])
    ajustes = {}
    if hist:
        try:  # aprender de los picks pasados tampoco detiene nada
            db.executescript(aprendizaje.ESQUEMA)
            ajustes = aprendizaje.activas(db)
        except Exception as e:
            avisos.append("Sin correcciones de picks: " + str(e)[:100])
    for p, fila in zip(partidos, pagina):
        r = None
        if proyector and p["estado"] == "pre":
            try:
                r = proyector.partido(p["local"], p["visita"], fila["bajas"])  # bajas ya por abreviatura
            except Exception as e:
                avisos.append("Sin proyección para %s @ %s: %s" % (p["visita"], p["local"], str(e)[:80]))
            if r:
                db.execute("INSERT OR IGNORE INTO proyecciones VALUES(?,?,?)", (
                    p["id"], ahora.isoformat(timespec="seconds"),
                    json.dumps({"proyeccion": r, "linea": fila["linea"], "bajas": fila["bajas"]})))
        elif p.get("id"):
            g = db.execute("SELECT datos FROM proyecciones WHERE partido=? ORDER BY creado DESC LIMIT 1",
                           (p["id"],)).fetchone()
            r = json.loads(g[0])["proyeccion"] if g else None
        fila["duela"] = r
        fila["picks"] = None  # solo partidos sin empezar: no se muestran líneas vencidas
        if r and hist and p["estado"] == "pre":
            try:
                x = picks.partido(proyector, hist, rivales, p["local"], p["visita"], fila["bajas"], r["margen"], cfg_picks,
                                  puntos=(r["local"], r["visita"]), ajustes=ajustes)
                fila["picks"] = x
                fila["regresa_hoy"] = [{"jugador": g["jugador"], "equipo": g["equipo"]}
                                       for g in x.get("regresos", []) if g["van"] <= 1]
                db.execute("INSERT OR IGNORE INTO candidatos VALUES(?,?,?)",
                           (p["id"], ahora.isoformat(timespec="seconds"), json.dumps(x["lista"])))
                aprendizaje.guardar_proyeccion(db, p["id"], ahora.isoformat(timespec="seconds"), x["jugadores"])
            except Exception as e:
                avisos.append("Sin picks para %s @ %s: %s" % (p["visita"], p["local"], str(e)[:80]))
        fila["mercado_margen"] = margen_mercado(fila["linea"], p["local"], p["visita"])
    db.commit()


def dias_de_temporada(anio, hasta):
    d = date(anio - 1, 10, 1)
    fin = min(date(anio, 6, 30), hasta)
    while d <= fin:
        yield d
        d += timedelta(days=1)


def cargar_calendario(db, consulta, temporadas, ahora, limite_dias, hablar=lambda m: None):
    """Baja, del más reciente al más antiguo, los días que faltan."""
    ayer = hoy_nba(ahora) - timedelta(days=1)
    actual = temporada_de(hoy_nba(ahora))
    hechos = {r[0] for r in db.execute("SELECT dia FROM dias")}
    faltan = sorted((d for a in range(actual - temporadas, actual + 1) for d in dias_de_temporada(a, ayer)
                     if d.isoformat() not in hechos), reverse=True)
    errores = 0
    for i, d in enumerate(faltan[:limite_dias]):
        try:
            datos, vencido, _ = consulta.pedir(ESPN + "scoreboard?dates=" + d.strftime("%Y%m%d"), guardar=False)
        except ErrorFuente as e:
            errores += 1
            if e.codigo in (403, 429) or errores >= 5:
                hablar("      Se detiene la descarga: " + str(e))
                break
            continue
        partidos = leer_marcador(datos, d)
        guardar_partidos(db, partidos, ahora)
        # un día solo se da por cerrado si no quedan partidos sin terminar (salvo que ya sea antiguo)
        if all(p["estado"] in ("final", "post") for p in partidos) or (ayer - d).days > 3:
            db.execute("INSERT OR IGNORE INTO dias VALUES(?)", (d.isoformat(),))
        db.commit()
        if i and i % 25 == 0:
            hablar("      %d de %d días..." % (i, min(len(faltan), limite_dias)))
    return max(0, len(faltan) - limite_dias)


def ultima_linea(db, p):
    """ESPN quita la línea al empezar el partido: se muestra la última guardada antes."""
    if p["linea"] or not p.get("id"):
        return p["linea"]
    r = db.execute("SELECT detalle, total FROM lineas WHERE partido=? ORDER BY visto DESC LIMIT 1",
                   (p["id"],)).fetchone()
    return {"detalle": r[0], "total": r[1], "guardada": True} if r else None


def leer_lesiones(json_les):
    salida = {}
    for eq in json_les.get("injuries", []):
        salida[eq.get("displayName", "")] = [
            {"jugador": x["athlete"]["displayName"], "estado": x.get("status", "?"), "fuente": "ESPN"}
            for x in eq.get("injuries", [])]
    return salida


def contra_mercado(db):
    """Compara lo proyectado antes de cada partido ya terminado con la última línea que se vio entonces."""
    dif_d, dif_c, tot_d, tot_c, gana, pierde = [], [], [], [], 0, 0
    for pid, local, visita, pl, pv in db.execute(
            "SELECT DISTINCT p.id,p.local,p.visita,p.pts_local,p.pts_visita FROM partidos p "
            "JOIN proyecciones y ON y.partido=p.id WHERE p.estado='final'").fetchall():
        texto = db.execute("SELECT datos FROM proyecciones WHERE partido=? ORDER BY creado DESC LIMIT 1",
                           (pid,)).fetchone()[0]
        d = json.loads(texto)
        linea, r = d.get("linea"), d["proyeccion"]
        casa, real = margen_mercado(linea, local, visita), pl - pv
        if casa is not None:
            dif_d.append(abs(r["margen"] - real))
            dif_c.append(abs(casa - real))
            if r["margen"] != casa and real != casa:
                if (r["margen"] > casa) == (real > casa):
                    gana += 1
                else:
                    pierde += 1
        if linea and linea.get("total"):
            tot_d.append(abs(r["total"] - pl - pv))
            tot_c.append(abs(linea["total"] - pl - pv))
    media = lambda x: round(sum(x) / len(x), 2) if x else None
    return {"partidos": len(dif_d), "margen_duela": media(dif_d), "margen_casa": media(dif_c),
            "totales": len(tot_d), "total_duela": media(tot_d), "total_casa": media(tot_c),
            "lado_bien": gana, "lado_mal": pierde}


def correcciones(raiz, lesiones):
    """correcciones.csv (equipo,jugador,estado): ajustes a mano. equipo = nombre completo en inglés."""
    ruta = Path(raiz) / "correcciones.csv"
    if not ruta.exists():
        return lesiones
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not r.get("equipo") or not r.get("jugador"):
                continue
            lista = [x for x in lesiones.get(r["equipo"], []) if x["jugador"] != r["jugador"]]
            lista.append({"jugador": r["jugador"], "estado": r.get("estado", "?"), "fuente": "a mano"})
            lesiones[r["equipo"]] = lista
    return lesiones


# El calendario de la NBA usa otras abreviaturas que ESPN
CDN_A_ESPN = {"GSW": "GS", "NYK": "NY", "SAS": "SA", "NOP": "NO", "UTA": "UTAH", "WAS": "WSH"}


def partido_cdn(g, inicio):
    p = {"id": "cdn-%s" % g.get("gameId", inicio + g["homeTeam"]["teamTricode"]), "inicio": inicio,
         "estado": {2: "in", 3: "final"}.get(g.get("gameStatus"), "pre"), "linea": None}
    for lado, llave in (("local", "homeTeam"), ("visita", "awayTeam")):
        t = g[llave]
        p[lado] = CDN_A_ESPN.get(t["teamTricode"], t["teamTricode"])
        p[lado + "_nombre"] = ("%s %s" % (t.get("teamCity", ""), t.get("teamName", ""))).strip()
    return p


def partidos_de_hoy(db, consulta, ahora, fuentes):
    dia = hoy_nba(ahora)
    try:
        datos, vencido, motivo = consulta.pedir(ESPN + "scoreboard?dates=" + dia.strftime("%Y%m%d"), 600)
        partidos = leer_marcador(datos, dia)
        guardar_partidos(db, partidos, ahora)
        db.commit()
        fuentes.append({"nombre": "ESPN partidos y líneas", "estado": "vencido" if vencido else "ok", "detalle": motivo})
        return partidos
    except (ErrorFuente, KeyError) as e:
        fuentes.append({"nombre": "ESPN partidos y líneas", "estado": "falló", "detalle": str(e)})
    try:
        datos, vencido, motivo = consulta.pedir(CDN, 3600)
        partidos = []
        for jornada in datos["leagueSchedule"]["gameDates"]:
            for g in jornada["games"]:
                inicio = g.get("gameDateTimeUTC", "")
                if inicio and (datetime.fromisoformat(inicio.replace("Z", "+00:00")) - timedelta(hours=5)).date() == dia:
                    partidos.append(partido_cdn(g, inicio))
        fuentes.append({"nombre": "Calendario NBA (respaldo)", "estado": "vencido" if vencido else "ok", "detalle": motivo})
        return partidos
    except (ErrorFuente, KeyError, ValueError) as e:
        fuentes.append({"nombre": "Calendario NBA (respaldo)", "estado": "falló", "detalle": str(e)})
    return None


def actualizar(raiz, consulta, cfg, ahora, previo, hablar=lambda m: None, bajar_oficial=oficial.bajar_reporte, bajar_csv=None):
    db = abrir(raiz)
    fuentes, avisos = [], []
    partidos = partidos_de_hoy(db, consulta, ahora, fuentes)
    jornada = hoy_nba(ahora)
    if partidos == []:  # día sin partidos: buscar la siguiente jornada
        for n in range(1, 8):
            d = hoy_nba(ahora) + timedelta(days=n)
            try:
                datos, _, _ = consulta.pedir(ESPN + "scoreboard?dates=" + d.strftime("%Y%m%d"), 3600)
                siguientes = leer_marcador(datos, d)
            except (ErrorFuente, KeyError):
                break
            if siguientes:
                partidos, jornada = siguientes, d
                guardar_partidos(db, partidos, ahora)
                db.commit()
                break
    try:
        datos, vencido, motivo = consulta.pedir(ESPN + "injuries", 900)
        lesiones = leer_lesiones(datos)
        fuentes.append({"nombre": "ESPN lesiones", "estado": "vencido" if vencido else "ok", "detalle": motivo})
    except (ErrorFuente, KeyError) as e:
        lesiones = None
        fuentes.append({"nombre": "ESPN lesiones", "estado": "falló", "detalle": str(e)})
    restantes = cargar_calendario(db, consulta, cfg.get("temporadas_historial", 3), ahora,
                                  cfg.get("dias_por_corrida", 10), hablar)
    cargar_cajas(db, consulta, cfg.get("cajas_por_corrida", 40))

    plantillas = cargar_plantillas(db, consulta)
    avisos.extend(en_dos_equipos(db))
    fuentes.append({"nombre": "ESPN plantillas", "estado": "ok" if plantillas == 30 else "incompleto",
                    "detalle": "%d de 30 equipos" % plantillas})

    datos_de = ahora.isoformat(timespec="seconds")
    if partidos is None:
        partidos_pag = previo.get("partidos", [])
        datos_de = previo.get("datos_de")
        avisos.append("No se pudieron leer los partidos; se muestra el último dato bueno.")
    else:
        todas = dict(lesiones or {})
        pendientes = []
        for equipo, lista in reporte_oficial(ahora, jornada, fuentes, bajar_oficial).items():
            if lista is None:
                pendientes.append(equipo)
            else:
                todas[equipo] = [x for x in lista if x["estado"] != "Available"]
        if pendientes:
            avisos.append("Aún sin entregar reporte oficial (se usa ESPN): " + ", ".join(pendientes))
        todas = correcciones(raiz, todas)
        partidos_pag = [{
            "visita": p["visita"], "local": p["local"], "inicio": p["inicio"], "estado": p["estado"],
            "linea": ultima_linea(db, p), "marcador": [p.get("pts_visita"), p.get("pts_local")],
            "descanso": {p[l]: contexto.descanso(db, p[l], p["local"], jornada) for l in ("visita", "local")},
            "bajas": {p[l]: todas.get(p[l + "_nombre"], []) for l in ("visita", "local")},
        } for p in partidos]
        for fila in partidos_pag:
            for equipo, lista in fila["bajas"].items():
                fila["bajas"][equipo], dudosos = con_plantilla(db, equipo, lista)
                avisos.extend("%s (%s): no pude saber quién es en la plantilla; revisa a mano." % (n, equipo)
                              for n in dudosos)
        proyectar(db, partidos, partidos_pag, jornada, ahora, avisos, cfg.get("picks"))
        try:  # las estadísticas nunca deben impedir la actualización
            tabla = equipos.estadisticas(db, temporada_de(jornada), jornada)
            for fila in partidos_pag:
                fila["equipos"] = {fila[l]: tabla.get(fila[l]) for l in ("visita", "local")}
        except Exception as e:
            avisos.append("Sin estadísticas de equipo: " + str(e)[:100])
        try:  # igual: el estimado nunca detiene la actualización
            if bajar_csv:
                try:
                    estimado.completar(db, temporada_de(jornada), bajar_csv)
                except (OSError, ValueError) as e:
                    avisos.append("No se pudo bajar el historial de equipos: " + str(e)[:80])
            calculo = estimado.Estimador(db, jornada)
            for fila in partidos_pag:
                fila["estimado"] = calculo.partido(fila["local"], fila["visita"])
        except Exception as e:
            avisos.append("Sin estimado de equipos: " + str(e)[:100])
        try:  # rival por posición: un argumento más, nunca detiene la actualización
            posicion.anotar(db, picks.historial(db, jornada), partidos_pag, jornada)
        except Exception as e:
            avisos.append("Sin rival por posición: " + str(e)[:100])
        try:  # con él / sin él: solo se muestra, nunca detiene la actualización
            for fila in partidos_pag:
                fila["sin_el"] = sin_el.partido(db, fila, temporada_de(jornada))
        except Exception as e:
            avisos.append("Sin datos de con él / sin él: " + str(e)[:100])
        try:  # las recomendaciones nunca detienen la actualización
            db.executescript(recomendar.ESQUEMA)
            for p, fila in zip(partidos, partidos_pag):
                if p.get("estado") == "pre" and p.get("id") and fila.get("duela"):
                    fila["recomienda"] = recomendar.partido(fila, cfg.get("recomendar"))
                    fila["escalera"] = recomendar.escalera(fila, cfg.get("recomendar"))
                    if ventaja._antes_de_empezar(p.get("inicio"), ahora):
                        recomendar.guardar(db, p["id"], ahora.isoformat(timespec="seconds"), fila["recomienda"])
            db.commit()
        except Exception as e:
            avisos.append("Sin recomendaciones: " + str(e)[:100])
        try:  # medir la ventaja nunca detiene la actualización
            db.executescript(ventaja.ESQUEMA)
            ventaja.guardar(db, partidos, partidos_pag, ahora, margen_mercado)
            for p, fila in zip(partidos, partidos_pag):
                if p.get("estado") == "pre" and p.get("id"):
                    fila["cambios"] = ventaja.cambios(db, p["id"])
        except Exception as e:
            avisos.append("No se pudo guardar el registro de la proyección: " + str(e)[:100])
    if lesiones is None:
        avisos.append("Sin reporte de lesiones: las bajas pueden estar incompletas.")

    cobertura = [{"temporada": t, "partidos": n, "con_cuartos": q, "con_jugadores": c, "con_aviso": a, "con_periodos": pp}
                 for t, n, q, c, a, pp in db.execute(
        "SELECT temporada, COUNT(*), SUM(cuartos_local<>''), SUM(caja), SUM(aviso<>''), SUM(detalle=1) FROM partidos "
        "WHERE estado='final' AND tipo IN (2,3,5) GROUP BY temporada ORDER BY temporada DESC")]
    mercado = contra_mercado(db)
    try:
        db.executescript(ventaja.ESQUEMA)
        medicion = dict(ventaja.medir(db), autopsia=ventaja.autopsia(db))
    except Exception as e:
        medicion = None
        avisos.append("Sin medición de ventaja: " + str(e)[:100])
    try:
        db.executescript(aprendizaje.ESQUEMA)
        calificados = aprendizaje.resumen(db)
    except Exception as e:
        calificados = None
        avisos.append("Sin calificación de picks: " + str(e)[:100])
    try:
        modelo_equipo = estimado.resumen_para_pagina()
    except (OSError, ValueError, KeyError):
        modelo_equipo = None
    try:
        record = recomendar.resumen(db)
        top = recomendar.mejores(partidos_pag)
        combinadas = recomendar.parlays(partidos_pag, cfg=cfg.get("recomendar"))
    except Exception as e:
        record = top = combinadas = None
        avisos.append("Sin calificación de recomendaciones: " + str(e)[:100])
    try:  # guardar y calificar los parlays tampoco detiene nada
        recomendar.guardar_parlays(db, jornada, ahora.isoformat(timespec="seconds"), combinadas,
                                   {"%s @ %s" % (p["visita"], p["local"]): p.get("id") for p in partidos or []})
        db.commit()
        historial = recomendar.historial_parlays(db)
    except Exception as e:
        historial = None
        avisos.append("Sin historial de parlays: " + str(e)[:100])
    db.close()
    try:
        ruta = Path(__file__).parent / "parametros.json"
        guardado = json.loads(ruta.read_text(encoding="utf-8"))
        prueba = dict(guardado["prueba"], calibracion=guardado.get("calibracion"))
    except (OSError, ValueError, KeyError):
        prueba = None
    return {"prueba": prueba, "mercado": mercado, "modelo_equipo": modelo_equipo, "ventaja": medicion, "picks_calificados": calificados, "mejores": top, "parlays": combinadas, "parlays_historial": historial, "recomendadas": record,
            "jornada": jornada.isoformat() if partidos is not None else previo.get("jornada"),
            "partidos": partidos_pag, "datos_de": datos_de, "fuentes": fuentes, "cobertura": cobertura,
            "dias_pendientes": restantes, "avisos": avisos}
