"""Califica los picks que Duela recomendó y, con evidencia suficiente, corrige sus probabilidades.

De cada partido terminado cuenta la última lista de picks guardada antes de empezar (no se puede modificar ni
borrar). La corrección por mercado solo se activa con 200 casos, 15 fechas y si, probada en fechas posteriores a
las usadas para ajustarla, mejora con intervalo que no incluye cero. No demuestra ventaja contra las casas.
"""
import json
import random
from datetime import datetime
from math import exp, log

from sports.nba.proyeccion import clave

MINIMO_CASOS = 200
MINIMO_DIAS = 15
FRENO = 15.0   # acerca la corrección a cero cuando hay pocos casos
TOPE = 0.5     # nunca mueve más de esto (en log-momios; ~12 puntos al 50%)
PARTES = {"pts": ("pts",), "reb": ("reb",), "ast": ("ast",), "tri": ("tri",), "pra": ("pts", "reb", "ast"),
          "pr": ("pts", "reb"), "pa": ("pts", "ast"), "ra": ("reb", "ast")}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS proy_jugadores(partido TEXT, creado TEXT, datos TEXT, PRIMARY KEY(partido, creado));
CREATE TRIGGER IF NOT EXISTS candidatos_fijos BEFORE UPDATE ON candidatos BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS candidatos_completos BEFORE DELETE ON candidatos BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
CREATE TRIGGER IF NOT EXISTS proy_fijas BEFORE UPDATE ON proy_jugadores BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS proy_completas BEFORE DELETE ON proy_jugadores BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def guardar_proyeccion(db, pid, cuando, jugadores):
    """Lo proyectado para cada jugador, para medir después cuánto falla."""
    filas = [[j["equipo"], j["jugador"], j["min"]] + [(j["curvas"].get(k) or {}).get("m") for k in ("pts", "reb", "ast")]
             for j in jugadores]
    db.execute("INSERT OR IGNORE INTO proy_jugadores VALUES(?,?,?)", (pid, cuando, json.dumps(filas)))


def _fecha(texto):
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))


def _ultima_antes(db, tabla, pid, inicio):
    for creado, datos in db.execute("SELECT creado,datos FROM %s WHERE partido=? ORDER BY creado DESC" % tabla, (pid,)):
        try:
            if _fecha(creado) < _fecha(inicio):
                return json.loads(datos)
        except (ValueError, TypeError):
            continue
    return None


def _caja(db, pid):
    return {(eq, clave(n)): {"min": mn, "pts": p, "reb": r, "ast": a, "tri": t} for eq, n, mn, p, r, a, t in
            db.execute("SELECT equipo,nombre,min,pts,reb,ast,triples FROM jugadores WHERE partido=?", (pid,))}


def _finales(db):
    return db.execute("SELECT id,dia,inicio,local,visita FROM partidos WHERE estado='final' AND caja=1 AND aviso='' "
                      "AND (id IN (SELECT partido FROM candidatos) OR id IN (SELECT partido FROM proy_jugadores)) "
                      "ORDER BY dia,id").fetchall()


def calificar(db):
    """(picks calificados en orden de fecha, cuántos quedaron anulados porque el jugador no jugó)."""
    salida, anulados = [], 0
    for pid, dia, inicio, local, visita in _finales(db):
        lista = _ultima_antes(db, "candidatos", pid, inicio)
        if not lista:
            continue
        caja = _caja(db, pid)
        for c in lista:
            j = caja.get((c["equipo"], clave(c["jugador"])))
            if not j or not j["min"]:
                anulados += 1
                continue
            real = sum(j[s] for s in PARTES[c["mercado"]])
            if real == c["linea"]:
                anulados += 1
                continue
            salida.append({"dia": dia, "pid": pid, "equipo": c["equipo"], "partido": "%s @ %s" % (visita, local), "jugador": c["jugador"],
                           "mercado": c["mercado"], "lado": c["lado"], "linea": c["linea"], "real": real,
                           "p": c["p"], "p_modelo": c.get("p_modelo", c["p"]), "seccion": c["seccion"],
                           "calidad": c["calidad"], "gano": int((real > c["linea"]) == (c["lado"] == "más"))})
    return salida, anulados


def ajustar(p, d):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return 1 / (1 + exp(-(log(p / (1 - p)) + d)))


def _desplazamiento(casos):
    """Corrección que mejor explica los aciertos (Newton), acercada a cero."""
    d = 0.0
    for _ in range(20):
        q = [(ajustar(c["p_modelo"], d), c["gano"]) for c in casos]
        d += (sum(g - p for p, g in q) - FRENO * d) / (sum(p * (1 - p) for p, _ in q) + FRENO)
        d = max(-TOPE, min(TOPE, d))
    return d


def _perdida(c, d):
    p = ajustar(c["p_modelo"], d)
    return -log(p if c["gano"] else 1 - p)


def _mejora_fuera_de_muestra(casos, dias):
    """Extremo bajo (90%) de la mejora en la segunda mitad de las fechas, usando solo fechas anteriores."""
    por_dia = {d: [c for c in casos if c["dia"] == d] for d in dias}
    antes = [c for d in dias[:len(dias) // 2] for c in por_dia[d]]
    bloques = []
    for dia in dias[len(dias) // 2:]:
        d = _desplazamiento(antes)
        hoy = por_dia[dia]
        bloques.append((sum(_perdida(c, 0) - _perdida(c, d) for c in hoy), len(hoy)))
        antes += hoy
    azar = random.Random(1)
    muestras = []
    for _ in range(1000):
        s = azar.choices(bloques, k=len(bloques))
        muestras.append(sum(x for x, _ in s) / max(sum(n for _, n in s), 1))
    return sorted(muestras)[50]


def correcciones(calificados):
    """{mercado: {casos, fechas, activa, d}}"""
    salida = {}
    for mercado in PARTES:
        casos = [c for c in calificados if c["mercado"] == mercado]
        if not casos:
            continue
        dias = sorted({c["dia"] for c in casos})
        x = {"casos": len(casos), "fechas": len(dias), "activa": False, "d": 0.0}
        if len(casos) >= MINIMO_CASOS and len(dias) >= MINIMO_DIAS and _mejora_fuera_de_muestra(casos, dias) > 0:
            x["activa"], x["d"] = True, round(_desplazamiento(casos), 3)
        salida[mercado] = x
    return salida


def activas(db):
    return {m: x["d"] for m, x in correcciones(calificar(db)[0]).items() if x["activa"]}


def _grupo(casos):
    n = len(casos)
    return {"n": n, "ganados": sum(c["gano"] for c in casos),
            "dicho": round(100 * sum(c["p"] for c in casos) / n) if n else None}


def error_jugadores(db):
    """Cuánto falla la proyección de minutos, puntos, rebotes y asistencias de quienes sí jugaron."""
    dif = {k: [] for k in ("min", "pts", "reb", "ast")}
    for pid, _, inicio, _, _ in _finales(db):
        caja = _caja(db, pid)
        for fila in _ultima_antes(db, "proy_jugadores", pid, inicio) or []:
            j = caja.get((fila[0], clave(fila[1])))
            if not j or not j["min"]:
                continue
            for k, v in zip(dif, fila[2:]):
                if v is not None:
                    dif[k].append(j[k] - v)
    return {k: {"n": len(v), "error": round(sum(map(abs, v)) / len(v), 1), "sesgo": round(sum(v) / len(v), 1)}
            for k, v in dif.items() if v}


# Autopsia: por qué no pegó cada pick fallado. Solo describe; no cambia ningún porcentaje.
PALIZA = 18         # puntos de diferencia final para llamarlo paliza
MIN_DISTINTOS = 4   # minutos (o 15% de lo proyectado) para decir que no jugó lo esperado
CAUSAS = ("paliza", "menos_min", "mas_min", "poquito", "estimacion")


def _causa(c, proy, real, margen):
    """Primero lo que pasó con sus minutos; si jugó lo esperado, por cuánto falló."""
    dif, umbral = real - proy, max(MIN_DISTINTOS, 0.15 * proy)
    if c["lado"] == "más" and dif <= -umbral:
        return "paliza" if margen >= PALIZA else "menos_min"
    if c["lado"] == "menos" and dif >= umbral:
        return "mas_min"
    cerca = 0.5 if c["mercado"] in ("reb", "ast", "tri") else 1.5
    return "poquito" if abs(c["real"] - c["linea"]) <= cerca else "estimacion"


def _minutos_inestables(db, c, proy):
    """Puede jugar mucho más de lo previsto: suplente, o en sus últimos 10 ya jugó 8+ minutos arriba."""
    previos = [r[0] for r in db.execute(
        "SELECT j.min FROM jugadores j JOIN partidos p ON p.id=j.partido WHERE j.equipo=? AND j.nombre=? "
        "AND p.dia<? AND j.min>0 ORDER BY p.dia DESC LIMIT 10", (c["equipo"], c["jugador"], c["dia"]))]
    return proy < 24 or bool(previos) and max(previos) - proy >= 8


def _acierto(lista):
    return {"n": len(lista), "ganados": sum(c["gano"] for c in lista)}


def autopsia_picks(db, casos):
    listas, cajas, margenes, revisados = {}, {}, {}, []
    for c in casos:
        pid = c["pid"]
        if pid not in cajas:
            inicio, a, b = db.execute("SELECT inicio,pts_local,pts_visita FROM partidos WHERE id=?", (pid,)).fetchone()
            lista = _ultima_antes(db, "proy_jugadores", pid, inicio) or []
            listas[pid] = {(f[0], clave(f[1])): f[2] for f in lista}
            cajas[pid] = _caja(db, pid)
            margenes[pid] = abs((a or 0) - (b or 0))
        llave = (c["equipo"], clave(c["jugador"]))
        proy, real = listas[pid].get(llave), cajas[pid][llave]["min"]
        if proy:
            revisados.append(dict(c, min_proy=round(proy), min_real=round(real),
                                  normal=abs(real - proy) < max(MIN_DISTINTOS, 0.15 * proy),
                                  causa=None if c["gano"] else _causa(c, proy, real, margenes[pid])))
    fallos = [c for c in revisados if not c["gano"]]
    menos = [(c, _minutos_inestables(db, c, c["min_proy"])) for c in revisados if c["lado"] == "menos"]
    ayer = max((c["dia"] for c in casos), default=None)
    contar = lambda lista: {k: sum(c["causa"] == k for c in lista) for k in CAUSAS}
    acierto = lambda lista: {"n": len(lista), "ganados": sum(c["gano"] for c in lista)}
    return {"lados": {lado: _acierto([c for c in casos if c["lado"] == lado]) for lado in ("más", "menos")},
            "menos_minutos": {"estables": _acierto([c for c, inestable in menos if not inestable]),
                              "inestables": _acierto([c for c, inestable in menos if inestable])},
            "ayer": dict(_acierto([c for c in casos if c["dia"] == ayer]), dia=ayer),
            "n": len(revisados), "sin_minutos": len(casos) - len(revisados), "fallos": len(fallos),
            "causas": contar(fallos),
            "mercado": {m: dict(contar([c for c in fallos if c["mercado"] == m]),
                                fallos=sum(c["mercado"] == m for c in fallos))
                        for m in sorted({c["mercado"] for c in fallos})},
            "normales": acierto([c for c in revisados if c["normal"]]),
            "distintos": acierto([c for c in revisados if not c["normal"]]),
            "ultimos": [{k: c[k] for k in ("dia", "partido", "jugador", "mercado", "lado", "linea", "real",
                                           "min_proy", "min_real", "causa")} for c in fallos[-25:]][::-1]}


def resumen(db):
    casos, anulados = calificar(db)
    por = lambda campo: {v: _grupo([c for c in casos if c[campo] == v]) for v in sorted({c[campo] for c in casos})}
    return {"total": _grupo(casos), "anulados": anulados, "mercado": por("mercado"), "seccion": por("seccion"),
            "correcciones": correcciones(casos), "minimo": MINIMO_CASOS, "minimo_fechas": MINIMO_DIAS,
            "jugadores": error_jugadores(db), "autopsia": autopsia_picks(db, casos),
            "ultimos": [{k: c[k] for k in ("dia", "partido", "jugador", "mercado", "lado", "linea", "real", "gano")}
                        for c in casos[-40:]][::-1]}
