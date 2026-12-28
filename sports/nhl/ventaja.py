"""NHL H8: califica las fotos guardadas antes de cada partido, aprende y mide si hay ventaja. Sin internet.

Califica la ÚLTIMA foto anterior al inicio. Quien no jugó no cuenta. Corrige un mercado solo con suficientes casos y
fechas y si, ajustada con la primera mitad, mejora en la segunda (intervalo del 90% arriba de cero). "Ventaja": apuesta
simulada de 1 unidad donde Duela decía que la línea publicada pagaba de más; validada solo con 200 apuestas y ganancia
demostrada en la segunda mitad.
"""
import json
import math
from datetime import datetime

from sports.nhl import evaluar as ev, evaluar_jugadores as ej, historial, mercados as me, modelo as m
from sports.nhl import pagina as pg, picks, probabilidad_jugadores as pj, recolector as r

AJUSTES = {"aprender_casos": 200, "aprender_fechas": 15, "margen_momio": 0.05}   # config.json, apartado "nhl"
APUESTAS_MIN = 200
TOPE = 0.5            # la corrección nunca mueve más que esto (en escala logística)
MINUTOS_CIERRE = 180  # la línea de cierre vale si se vio así de cerca del inicio


def corregir(p, d):
    if not d or not 0 < p < 1:
        return p
    return 1 / (1 + math.exp(-(math.log(p / (1 - p)) + d)))


def desplazamiento(casos):
    """casos = [(fecha, p, salió)]. Cuánto hay que mover p para que cuadre con lo que pasó."""
    d = 0.0
    for _ in range(8):
        g = h = 0.0
        for _, p, y in casos:
            q = corregir(min(max(p, 1e-4), 1 - 1e-4), d) if d else min(max(p, 1e-4), 1 - 1e-4)
            g, h = g + y - q, h + q * (1 - q)
        d = max(-TOPE, min(TOPE, d + g / (h + 1)))
    return d


def aprender(casos_por_mercado, conf):
    """{mercado: d} solo de los que demuestran mejorar fuera de muestra."""
    salida = {}
    for mercado, casos in casos_por_mercado.items():
        fechas = sorted({c[0] for c in casos})
        if len(casos) < conf["aprender_casos"] or len(fechas) < conf["aprender_fechas"]:
            continue
        mitad = fechas[len(fechas) // 2]
        d = desplazamiento([c for c in casos if c[0] < mitad])
        despues = [c for c in casos if c[0] >= mitad]
        mejora = [ev.perdida(p, y) - ev.perdida(corregir(p, d), y) for _, p, y in despues]
        if ej.intervalo([c[0] for c in despues], mejora)[0] > 0:
            salida[mercado] = round(desplazamiento(casos), 3)
    return salida


def compuerta(apuestas):
    """apuestas = [(fecha, ganancia)] en orden de fecha."""
    n = len(apuestas)
    if n < APUESTAS_MIN:
        return "en sombra"
    a, b = apuestas[:n // 2], apuestas[n // 2:]
    bajo = ej.intervalo([f for f, _ in b], [g for _, g in b])[0]
    return "validada" if sum(g for _, g in a) > 0 and bajo > 0 else "no pasa"


def opciones_de_linea(linea):
    """[(tipo, mercado, índice de la opción, momio, momios de ambos lados)] de lo que la línea permite apostar."""
    mom, salida = linea["momios"], []
    if all(mom["ml"]):
        salida += [("Ganador", "moneyline", i, mom["ml"][i], mom["ml"]) for i in (0, 1)]
    if all(mom["puck"]) and linea["puck"] in (-1.5, 1.5):
        if linea["puck"] == -1.5:
            salida += [("Puck line", "puck_local_-1.5", i, mom["puck"][i], mom["puck"]) for i in (0, 1)]
        else:  # la opción 0 es la visita -1.5
            par = mom["puck"][::-1]
            salida += [("Puck line", "puck_visita_-1.5", i, par[i], par) for i in (0, 1)]
    if all(mom["total"]) and linea["total"] is not None:
        salida += [("Total", "total_%s" % float(linea["total"]), i, mom["total"][i], mom["total"]) for i in (0, 1)]
    return salida


def _ultima(db, tabla, partido, inicio):
    for visto, datos in db.execute("SELECT visto,datos FROM %s WHERE partido=? ORDER BY visto DESC" % tabla,
                                   (partido,)):
        if datetime.fromisoformat(visto) < inicio:
            return json.loads(datos)
    return None


def _movimientos(live, pid, inicio, margen):
    """{tipo: [puntos]}: desde la PRIMERA foto con línea hasta la línea final. Positivo = se movió hacia Duela."""
    primera = None
    for visto, datos in live.execute("SELECT visto,datos FROM fotos WHERE partido=? ORDER BY visto", (pid,)):
        d = json.loads(datos)
        if datetime.fromisoformat(visto) < inicio and d.get("linea"):
            primera = d
            break
    revisado = live.execute("SELECT visto_antes FROM partidos WHERE id=?", (pid,)).fetchone()[0]
    cierre = pg.linea_de(live, pid)
    if not primera or not cierre or not revisado:
        return {}
    revisado, visto = datetime.fromisoformat(revisado), datetime.fromisoformat(cierre["visto"])
    if not 0 <= (inicio - revisado).total_seconds() <= MINUTOS_CIERRE * 60 or visto >= inicio:
        return {}
    final = {(t, mk, j): x for t, mk, j, _, x in opciones_de_linea(cierre)}
    sale = {}
    for tipo, k, i, momio, par in opciones_de_linea(primera["linea"]):
        p = primera["p"].get(k)
        if p is None or (tipo, k, i) not in final or (p if i == 0 else 1 - p) * momio - 1 < margen:
            continue
        x = final[tipo, k, i]
        sale.setdefault(tipo, []).append(pg.sin_margen(x[i], x[1 - i]) - pg.sin_margen(par[i], par[1 - i]))
    return sale


def _reales(hist, game_id):
    """{id: {estadística: lo que hizo}} de quienes jugaron."""
    salida = {}
    for pid, g, a, tiros, hits, bloqueos, seg in hist.execute(
            "SELECT player_id,goals,assists,shots_on_goal,hits,blocked_shots,segundos FROM patinadores "
            "WHERE game_id=?", (game_id,)):
        if seg:
            salida[pid] = {"goles": g or 0, "asistencias": a or 0, "puntos": (g or 0) + (a or 0),
                           "tiros": tiros or 0, "hits": hits or 0, "bloqueos": bloqueos or 0}
    for pid, titular, atajadas in hist.execute("SELECT player_id,titular,atajadas FROM porteros WHERE game_id=?",
                                               (game_id,)):
        if titular:
            salida[pid] = {"atajadas": atajadas or 0}
    return salida


def medir(raiz, prob=None):
    """(resumen para la página, {mercado: corrección activa})."""
    conf = dict(AJUSTES, **{k: v for k, v in pg.ajustes_de(raiz).items() if k in AJUSTES})
    prob = prob or json.loads(pj.PARAMETROS.read_text(encoding="utf-8"))
    hist, live = historial.abrir(raiz), r.abrir(raiz)
    casos, mercado, apuestas, candidatos, cache, movidas = {}, {}, {}, {}, {}, {}
    partidos = anulados = 0
    try:
        live.executescript(pg.ESQUEMA_FOTOS + picks.ESQUEMA)
        jugados = {(p["fecha"], p["local"], p["visita"]): p for p in m.cargar_partidos(hist)
                   if len(p["periodos"]) == 3}
        filas = live.execute("SELECT id,inicio,local,visita FROM partidos WHERE id IN (SELECT partido FROM fotos) "
                             "ORDER BY inicio").fetchall()
        for pid, texto, local, visita in filas:
            inicio = r.fecha(texto)
            fecha = inicio and pg.dia_este(inicio).isoformat()
            juego = jugados.get((fecha, local, visita))
            if not juego:
                continue
            foto = _ultima(live, "fotos", pid, inicio)
            if foto:
                partidos += 1
                salio = me.pasado(juego)
                for k, p in foto["p"].items():
                    if isinstance(p, list):   # tres vías: se mide la opción más probable, no se corrige
                        i = p.index(max(p))
                        mercado.setdefault(k, []).append((fecha, p[i], salio[k] == i))
                    else:
                        casos.setdefault(k, []).append((fecha, p, salio[k] == 0))
                        lado = p >= 0.5
                        mercado.setdefault(k, []).append((fecha, p if lado else 1 - p, (salio[k] == 0) == lado))
                linea = foto.get("linea")
                if linea:
                    for tipo, k, i, momio, par in opciones_de_linea(linea):
                        p = foto["p"].get(k)
                        if p is None:
                            continue
                        p = p if i == 0 else 1 - p
                        if p * momio - 1 < conf["margen_momio"]:
                            continue
                        apuestas.setdefault(tipo, []).append((fecha, momio - 1 if salio[k] == i else -1.0))
            for tipo, x in _movimientos(live, pid, inicio, conf["margen_momio"]).items():
                movidas.setdefault(tipo, []).extend(x)
            jug = _ultima(live, "fotos_jugadores", pid, inicio)
            if not jug:
                continue
            reales = _reales(hist, juego["id"])
            proyectados = [(i, x[2]) for i, x in jug["jugadores"].items()]
            proyectados += [(i, {"atajadas": x[1]}) for i, x in jug["porteros"].items()]
            for i, mus in proyectados:
                if i not in reales:
                    continue
                for stat, mu in mus.items():
                    if stat not in reales[i]:
                        continue
                    for linea in pj.LINEAS[stat]:
                        clave = (stat, linea, round(mu, 3))
                        if clave not in cache:
                            cache[clave] = pj.mas_y_empate(prob["dist"][stat], clave[2], linea)[0]
                        casos.setdefault(pj.nombre(stat, linea), []).append(
                            (fecha, cache[clave], reales[i][stat] > linea))
            for c in jug["candidatos"]:
                real = reales.get(c["id"], {}).get(c["stat"])
                anulados += c["id"] not in reales
                if real is not None:
                    salio = real > c["linea"] if c["lado"] == "mas" else real < c["linea"]
                    candidatos.setdefault(c["stat"], []).append((fecha, c["p"], salio))
    finally:
        hist.close()
        live.close()

    def grupo(v):
        return {"n": len(v), "dicho": round(100 * sum(x[1] for x in v) / len(v), 1),
                "paso": round(100 * sum(x[2] for x in v) / len(v), 1)}

    def apostado(tipo, v):
        movs = movidas.get(tipo, [])
        return {"n": len(v), "retorno": round(100 * sum(x[1] for x in v) / len(v), 1),
                "cierre": round(100 * sum(movs) / len(movs), 1) if movs else None, "con_cierre": len(movs),
                "estado": compuerta(v)}

    activas = aprender(casos, conf)
    todos = [x for v in candidatos.values() for x in v]
    return ({"partidos": partidos, "anulados": anulados, "minimo": APUESTAS_MIN,
             "mercados": {k: grupo(v) for k, v in mercado.items()},
             "apuestas": {k: apostado(k, v) for k, v in apuestas.items()},
             "candidatos": {k: grupo(v) for k, v in candidatos.items()},
             "total_candidatos": grupo(todos) if todos else None,
             "correcciones": activas, "casos_min": conf["aprender_casos"],
             "fechas_min": conf["aprender_fechas"]}, activas)
