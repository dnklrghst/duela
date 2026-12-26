"""NFL picks P5: califica los picks guardados antes de cada partido y, con evidencia suficiente, corrige.

Copia la idea de sports/nba/aprendizaje.py sin tocar la NBA. De cada partido cuenta la última foto guardada antes
de empezar (no se puede modificar). Los resultados salen de Cargar_NFL.cmd. La corrección por mercado solo se
activa con 200 casos, 8 semanas y si mejora en semanas que no se usaron para calcularla. No demuestra ventaja.
"""
import json
import random
from datetime import date
from math import exp, log

from sports.nfl import ajustes, historial
from sports.nfl import proyecciones as pr
from sports.nfl import recolector as r

MINIMO_CASOS, MINIMO_SEMANAS = 200, 8
FRENO, TOPE = 15.0, 0.5   # acerca la corrección a cero con pocos casos y nunca la deja pasar de aquí


def ajustar(p, d):
    """Mueve la probabilidad `d` en log-momios."""
    p = min(max(p, 1e-4), 1 - 1e-4)
    return 1 / (1 + exp(-(log(p / (1 - p)) + d)))


def _real(historial_db, juego):
    """{(equipo, jugador): valores} del partido, o None si sus estadísticas todavía no están."""
    pid, inicio, local, visita = juego
    dia = r.fecha(inicio).date()
    encontrado = None
    for g, espn, gameday, casa, fuera, temporada, semana in historial_db.execute(
            "SELECT game_id,espn,gameday,home_team,away_team,season,week FROM partidos "
            "WHERE home_team=? AND away_team=? AND home_score IS NOT NULL", (local, visita)):
        if espn == pid or abs((date.fromisoformat(gameday) - dia).days) <= 2:
            encontrado = g, temporada, semana
    if not encontrado:
        return None
    g, temporada, semana = encontrado
    salida, equipos = {}, set()
    cursor = historial_db.execute("SELECT * FROM jugadores WHERE game_id=?", (g,))
    columnas = [c[0] for c in cursor.description]
    for fila in cursor:
        x = dict(zip(columnas, fila))
        equipos.add(x["team"])
        salida[(x["team"], ajustes.nombre(x["player_display_name"]))] = pr.valores(x)
    if len(equipos) < 2:
        return None
    for equipo in (local, visita):  # estuvo en el campo y no tocó el balón: hizo cero, no se anula
        for n, in historial_db.execute("SELECT jugador FROM snaps WHERE season=? AND week=? AND team=? AND "
                                       "ofensiva>0", (temporada, semana, equipo)):
            salida.setdefault((equipo, n), pr.valores({}))
    return (temporada, semana), salida


def calificar(raiz):
    """(picks calificados en orden, anulados, {mercado: [lo que hizo - lo proyectado]})."""
    casos, anulados, errores = [], 0, {}
    lineas = r.abrir(raiz)
    try:
        if not lineas.execute("SELECT 1 FROM sqlite_master WHERE name='picks_fotos'").fetchone():
            return casos, anulados, errores
        juegos = lineas.execute("SELECT id,inicio,local,visita FROM partidos WHERE id IN "
                                "(SELECT partido FROM picks_fotos) ORDER BY inicio,id").fetchall()
        hist = historial.abrir(raiz)
        try:
            hist.executescript(ajustes.ESQUEMA)
            if not hist.execute("SELECT 1 FROM sqlite_master WHERE name='jugadores'").fetchone():
                return casos, anulados, errores
            for juego in juegos:
                encontrado = _real(hist, juego)
                if not encontrado:
                    continue
                semana, real = encontrado
                fotos = lineas.execute("SELECT creado,datos FROM picks_fotos WHERE partido=? ORDER BY creado DESC",
                                       (juego[0],))
                foto = next((json.loads(d) for c, d in fotos if r.fecha(c) < r.fecha(juego[1])), None)
                if not foto:
                    continue
                base = {"semana": semana, "partido": "%s @ %s" % (juego[3], juego[2])}
                hizo = lambda x: real.get((x["equipo"], ajustes.nombre(x["jugador"])))
                for c in foto["lista"]:
                    v = hizo(c)
                    if v is None or v[c["mercado"]] == c["linea"]:
                        anulados += 1
                        continue
                    x = v[c["mercado"]]
                    casos.append(dict(base, jugador=c["jugador"], mercado=c["mercado"], lado=c["lado"],
                                      linea=c["linea"], real=x, p=c["p"], p_modelo=c.get("p_modelo", c["p"]),
                                      gano=int((x > c["linea"]) == (c["lado"] == "más"))))
                for a in foto["anotadores"]:
                    v = hizo(a)
                    if v is None:
                        anulados += 1
                        continue
                    for n, clave in ((1, "p1"), (2, "p2")):
                        casos.append(dict(base, jugador=a["jugador"], mercado="anota_%d" % n, lado="más",
                                          linea=n - 0.5, real=v["anota"], p=a[clave],
                                          p_modelo=a.get(clave + "_modelo", a[clave]), gano=int(v["anota"] >= n)))
                for j in foto["jugadores"]:
                    v = hizo(j)
                    if v is not None:
                        for mercado, previsto in j["m"].items():
                            errores.setdefault(mercado, []).append(v[mercado] - previsto)
        finally:
            hist.close()
    finally:
        lineas.close()
    return casos, anulados, errores


def _desplazamiento(casos):
    d = 0.0
    for _ in range(20):
        q = [(ajustar(c["p_modelo"], d), c["gano"]) for c in casos]
        d += (sum(g - p for p, g in q) - FRENO * d) / (sum(p * (1 - p) for p, _ in q) + FRENO)
        d = max(-TOPE, min(TOPE, d))
    return d


def _perdida(c, d):
    p = ajustar(c["p_modelo"], d)
    return -log(p if c["gano"] else 1 - p)


def _mejora_fuera_de_muestra(casos, semanas):
    """Extremo bajo (90%) de la mejora en la segunda mitad de las semanas, usando solo semanas anteriores."""
    por = {s: [c for c in casos if c["semana"] == s] for s in semanas}
    antes = [c for s in semanas[:len(semanas) // 2] for c in por[s]]
    bloques = []
    for s in semanas[len(semanas) // 2:]:
        d = _desplazamiento(antes)
        bloques.append((sum(_perdida(c, 0) - _perdida(c, d) for c in por[s]), len(por[s])))
        antes += por[s]
    azar, muestras = random.Random(1), []
    for _ in range(1000):
        m = azar.choices(bloques, k=len(bloques))
        muestras.append(sum(x for x, _ in m) / max(sum(n for _, n in m), 1))
    return sorted(muestras)[50]


def correcciones(casos):
    salida = {}
    for mercado in sorted({c["mercado"] for c in casos}):
        suyos = [c for c in casos if c["mercado"] == mercado]
        semanas = sorted({c["semana"] for c in suyos})
        x = {"casos": len(suyos), "semanas": len(semanas), "activa": False, "d": 0.0}
        if len(suyos) >= MINIMO_CASOS and len(semanas) >= MINIMO_SEMANAS \
                and _mejora_fuera_de_muestra(suyos, semanas) > 0:
            x["activa"], x["d"] = True, round(_desplazamiento(suyos), 3)
        salida[mercado] = x
    return salida


def resumen(raiz):
    """(lo que muestra la página, {mercado: corrección activa})."""
    casos, anulados, errores = calificar(raiz)

    def grupo(v):
        return {"n": len(v), "ganados": sum(c["gano"] for c in v),
                "dicho": round(100 * sum(c["p"] for c in v) / len(v)) if v else None}

    cor = correcciones(casos)
    de_lista = [c for c in casos if not c["mercado"].startswith("anota")]
    datos = {"total": grupo(de_lista), "anulados": anulados, "minimo": MINIMO_CASOS,
             "minimo_semanas": MINIMO_SEMANAS, "activas": [m for m, x in cor.items() if x["activa"]],
             "mercado": {m: grupo([c for c in casos if c["mercado"] == m]) for m in cor},
             "errores": {m: {"n": len(v), "error": round(sum(map(abs, v)) / len(v), 1),
                             "sesgo": round(sum(v) / len(v), 1)} for m, v in errores.items()},
             "ultimos": [{k: c[k] for k in ("partido", "jugador", "mercado", "lado", "linea", "real", "gano")}
                         for c in de_lista[-40:]][::-1]}
    return datos, {m: x["d"] for m, x in cor.items() if x["activa"]}
