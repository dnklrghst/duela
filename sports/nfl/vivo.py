"""NFL fase 5: aplica el modelo a los partidos por jugarse, con lo guardado por Actualizar.cmd.

Lee datos/nfl.sqlite (líneas, quarterback esperado, lesionados de ESPN) y datos/nfl_historial.sqlite. No cambia nada.
"""
import json
from datetime import date, timedelta

from sports.nfl import ajustes, historial, modelo as m, previas, recolector as r, ver


def guardados(db, ahora):
    """Partidos que aún no empiezan, con su última línea, quarterbacks y lesionados guardados."""
    db.executescript(previas.ESQUEMA)
    salida = []
    for pid, inicio, local, visita in previas.proximos(db, ahora):
        linea = db.execute("SELECT spread_local,total,visto FROM lineas WHERE partido=? AND spread_local IS NOT NULL "
                           "AND total IS NOT NULL ORDER BY fuente<>'ESPN', visto DESC LIMIT 1", (pid,)).fetchone()
        salida.append({
            "id": pid, "inicio": inicio, "local": local, "visita": visita,
            "linea": None if not linea else {"spread_local": linea[0], "total": linea[1], "visto": linea[2]},
            "qb": ver.ultima(db, "qb", pid) or {},
            "clima": ver.ultima(db, "clima", pid),
            "bajas": {eq: ver.ultima(db, "bajas", pid, "AND equipo=?", (eq,)) for eq in (local, visita)},
        })
    return salida


def buscar(filas, juego):
    """El mismo partido en el historial: por el número de ESPN o, si falta, por equipos y fecha."""
    for p in filas:
        if p.get("espn") == juego["id"]:
            return p
    dia = juego["inicio"].date()
    for p in filas:
        if (p["home_team"], p["away_team"]) == (juego["local"], juego["visita"]) \
                and abs((date.fromisoformat(p["gameday"]) - dia).days) <= 2:
            return p
    return None


def proyectar(db, juegos, par, hoy):
    """(partidos proyectados, avisos generales). db es la base del historial."""
    partidos = m.cargar_partidos(db)
    extra = {g: e for g, e in db.execute("SELECT game_id,espn FROM partidos")}
    for p in partidos:
        p["espn"] = extra.get(p["game_id"])
    quarterbacks = {}
    for lado in ("home", "away"):
        for nombre, q in db.execute("SELECT %s_qb_name,%s_qb_id FROM partidos WHERE %s_qb_id IS NOT NULL "
                                    "ORDER BY gameday" % (lado, lado, lado)):
            quarterbacks[ajustes.nombre(nombre)] = q
    pases, snaps, fuera = ajustes.datos(db)
    fuera = dict(fuera)

    avisos = []
    ayer = (hoy - timedelta(days=1)).isoformat()
    atrasados = [p for p in partidos if p["gameday"] < ayer and not m.jugado(p)]
    sin_jugadas = [p for p in partidos if p["gameday"] < ayer and m.jugado(p) and p["season"] == max(x["season"] for x in partidos)
                   and (p["game_id"], p["home_team"]) not in pases]
    if atrasados or sin_jugadas:
        avisos.append("Al historial le faltan partidos recientes. Corre Actualizar.cmd; si sigue, mantenimiento\\Cargar_NFL.cmd.")

    elegidos = []
    for j in juegos:
        p = buscar(partidos, j)
        if not p or m.jugado(p):
            avisos.append("%s @ %s: no está en el historial (corre Cargar_NFL.cmd)." % (j["visita"], j["local"]))
            continue
        notas = []
        for lado, campo, equipo in (("local", "home_qb_id", j["local"]), ("visita", "away_qb_id", j["visita"])):
            nombre = j["qb"].get(lado)
            if not nombre:
                p[campo] = None
                notas.append("Sin quarterback anunciado de %s: no se ajusta por QB." % equipo)
                continue
            p[campo] = quarterbacks.get(ajustes.nombre(nombre))
            if not p[campo]:
                p[campo] = nombre  # sin historial: recibe el valor de un novato
                notas.append("%s no tiene historial: se toma como novato." % nombre)
            lista = j["bajas"].get(equipo) or []
            if any(ajustes.nombre(x[0]) == ajustes.nombre(nombre) and x[2] in ajustes.FUERA for x in lista):
                notas.append("OJO: %s aparece como fuera y sigue como titular de %s. No confíes en este ajuste."
                             % (nombre, equipo))
        for equipo in (j["local"], j["visita"]):
            llave = (p["season"], p["week"], equipo)
            lista = j["bajas"].get(equipo)
            if lista is not None:  # lo de ESPN es más nuevo que el reporte descargado
                fuera[llave] = {ajustes.nombre(n) for n, pos, estado in lista
                                if estado in ajustes.FUERA and pos != "QB"}
            elif llave not in fuera:
                notas.append("Sin lista de lesionados de %s." % equipo)
        elegidos.append((j, p, notas))

    elo = m.elo(partidos, par["elo"])
    var = ajustes.variables(partidos, (pases, snaps, fuera), par["bajas"]["conf"])
    car = m.caracteristicas(partidos, m.cargar_jugadas(db, par["modelo"]["limite_wp"]), par["modelo"])
    salida = []
    for j, p, notas in elegidos:
        g = p["game_id"]
        salida.append({**j, "margen": ajustes.margen(elo[g], var[g], par["bajas"]["coef"]),
                       "total_duela": m.proyectar(car[g], par["coef"])[1], "elo": elo[g], "notas": notas})
    return salida, avisos


def cargar(raiz, ahora, par):
    lineas = r.abrir(raiz)
    juegos = guardados(lineas, ahora)
    lineas.close()
    if not juegos:
        return [], ["No hay partidos próximos guardados. Corre Actualizar.cmd."]
    db = historial.abrir(raiz)
    try:
        if not db.execute("SELECT 1 FROM jugadas LIMIT 1").fetchone() or not ajustes.datos(db)[1]:
            return [], ["Falta el historial. Corre Cargar_NFL.cmd."]
        return proyectar(db, juegos, par, ahora.date())
    finally:
        db.close()
