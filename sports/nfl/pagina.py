"""NFL fase 6: escribe docs/nfl.json, lo que lee la pestaña NFL. Lo llama Actualizar.cmd antes de subir.

No usa internet y no calcula nada nuevo: usa vivo.proyectar (fase 5) y las cuentas de lineas.py. La página solo
muestra lo que viene aquí. Si algo falla, docs/nfl.json se queda como estaba y la NBA se publica igual.
El archivo es público: nunca lleva momios del usuario ni nombres de casas.
"""
import json
import sys
from pathlib import Path

from core import util
from sports.nfl import conteos, historial, lineas, periodos, picks, probabilidades as pr, recolector as r, ventaja, vivo

LEJOS = 6   # puntos de diferencia con la línea a partir de los cuales se avisa (igual que lineas.resumen)


def semanas(raiz):
    """{partido: (tipo, semana)}"""
    db = r.abrir(raiz)
    try:
        return {i: (t, s) for i, t, s in db.execute("SELECT id,tipo,semana FROM partidos")}
    finally:
        db.close()


def redondo(x):
    return None if x == float("inf") else round(x, 2)


def partido(juego, prob, semana):
    tipo, numero = semana
    linea = juego["linea"]
    base, margenes, totales = lineas.peldanos(juego, prob)
    # Probabilidad de cada resultado: con esto la página revisa cualquier línea sin recalcular el modelo.
    dist = {fuente: {"margen": [round(mar[k], 6) for k in pr.MARGENES], "total": [round(tot[k], 6) for k in pr.TOTALES]}
            for fuente, (mar, tot) in lineas.distribuciones(juego, prob).items()}
    return {
        "id": juego["id"], "inicio": juego["inicio"].isoformat(timespec="minutes"),
        "local": juego["local"], "visita": juego["visita"], "tipo": tipo, "semana": numero,
        "duela": {"margen": round(juego["margen"], 1), "total": round(juego["total_duela"], 1)},
        "linea": linea,
        "qb": {"local": juego["qb"].get("local"), "visita": juego["qb"].get("visita")},
        "avisos": juego["notas"],
        "lejos": bool(linea) and (abs(juego["margen"] + linea["spread_local"]) >= LEJOS
                                  or abs(juego["total_duela"] - linea["total"]) >= LEJOS),
        "escalera": {"base": base,
                     "margen": [[li, redondo(a), redondo(b)] for li, a, b in margenes],
                     "total": [[li, redondo(a), redondo(b)] for li, a, b in totales]},
        "dist": dist,
    }


def avisar_descansos(raiz, datos):
    """Semana 17 en adelante: un equipo muy arriba o muy abajo en la tabla puede guardar titulares."""
    finales = [p for p in datos["partidos"] if p["tipo"] == "REG" and (p["semana"] or 0) >= 17]
    if not finales:
        return
    db = historial.abrir(raiz)
    try:
        filas = db.execute("SELECT home_team,away_team,home_score,away_score FROM partidos WHERE game_type='REG' "
                           "AND home_score IS NOT NULL AND season=(SELECT MAX(season) FROM partidos WHERE "
                           "game_type='REG' AND home_score IS NOT NULL)").fetchall()
    finally:
        db.close()
    marca = {}
    for local, visita, a, b in filas:
        for equipo, favor, contra in ((local, a, b), (visita, b, a)):
            g, n = marca.get(equipo, (0, 0))
            marca[equipo] = (g + (1 if favor > contra else 0.5 if favor == contra else 0), n + 1)
    for p in finales:
        for equipo in (p["visita"], p["local"]):
            g, n = marca.get(equipo, (0, 0))
            if n >= 10 and not 0.3 < g / n < 0.7:
                p["avisos"] = list(p["avisos"]) + [
                    "OJO: %s (%g de %d ganados) podría cuidar titulares o probar suplentes en estas últimas semanas. "
                    "Confírmalo antes de usar picks de sus jugadores." % (equipo, g, n)]


def armar(juegos, avisos, cuando, prob, ahora):
    return {
        "generado": ahora.isoformat(timespec="seconds"),
        "avisos": [a.replace(" y vuelve a abrir esto", " y luego Actualizar.cmd") for a in avisos],
        "colchon": lineas.COLCHON, "vieja_h": lineas.VIEJA_H,
        "desde_margen": pr.MARGENES[0], "desde_total": pr.TOTALES[0],
        "partidos": [partido(j, prob, cuando.get(j["id"], ("", None))) for j in juegos],
    }


def generar(raiz, ahora, cargar=vivo.cargar):
    par = json.loads(pr.PARAMETROS.read_text(encoding="utf-8"))
    juegos, avisos = cargar(raiz, ahora, par)
    datos = armar(juegos, avisos, semanas(raiz), par["prob"], ahora)
    try:
        avisar_descansos(raiz, datos)
    except Exception as e:
        datos["avisos"].append("Sin aviso de descansos: " + str(e)[:100])
    try:  # medir la ventaja nunca impide mostrar los partidos
        datos["ventaja"] = ventaja.registrar(raiz, juegos, avisos, ahora)
    except Exception as e:
        datos["ventaja"] = None
        datos["avisos"].append("Sin medición de ventaja: " + str(e)[:100])
    try:  # puntos por equipo, mitades y cuartos (P6): si fallan, el resto se publica igual
        par_periodos = json.loads(periodos.PARAMETROS.read_text(encoding="utf-8"))
        for juego, salida in zip(juegos, datos["partidos"]):
            salida["periodos"] = periodos.para_pagina(juego, par["prob"], par_periodos)
        datos["periodos_calibrado"] = par_periodos["calibrado"]
    except Exception as e:
        datos["avisos"].append("Sin mitades ni cuartos: " + str(e)[:120])
    try:  # TDs, goles de campo, pérdidas y capturas
        par_conteos = json.loads(conteos.PARAMETROS.read_text(encoding="utf-8"))
        db = historial.abrir(raiz)
        try:
            por_partido = conteos.para_pagina(db, par_conteos, juegos)
        finally:
            db.close()
        for salida in datos["partidos"]:
            salida["conteos"] = por_partido[salida["id"]]
    except Exception as e:
        datos["avisos"].append("Sin estimado de TDs y capturas: " + str(e)[:120])
    try:  # los picks de jugador tampoco: sin ellos la página se publica igual
        picks.agregar(datos, raiz, juegos, ahora)
    except Exception as e:
        datos["avisos"].append("Sin picks de jugador: " + str(e)[:120])
    util.guardar_json(Path(raiz) / "docs" / "nfl.json", datos)
    return datos


def principal(raiz=util.RAIZ):
    try:
        datos = generar(raiz, util.ahora_utc())
    except Exception as e:
        util.hablar("NFL: no se pudo armar la página (" + str(e)[:200] + "). La NBA sigue normal.")
        return 1
    util.hablar("NFL: página con %d partidos." % len(datos["partidos"]))
    for a in datos["avisos"]:
        util.hablar("NFL aviso: " + a)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
