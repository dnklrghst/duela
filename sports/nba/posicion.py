"""Cuánto permite cada rival a la posición de un jugador (base, alero o pívot), solo con partidos anteriores.

Prueba del 30-dic-2026 con datos reales: este argumento AYUDA (+2.1); el rival en general NO SUMA."""
from bisect import bisect_left

import numpy as np

from sports.nba import picks
from sports.nba.proyeccion import clave

GRUPO_PARTIDOS = 25  # partidos del rival que cuentan para lo que permite a una posición
CAMBIO_POS = 0.05     # menos de 5% contra la liga no es argumento


def por_posicion(hist, posiciones):
    """función(rival, id, mercado, dia) -> % (como fracción) que ese rival permite a la posición del jugador frente
    a la liga, usando solo partidos anteriores. None si no se sabe la posición o hay poca muestra."""
    crudo = {}
    for j, filas in hist.items():
        g = posiciones.get(j)
        if not g:
            continue
        for f in filas:
            x = crudo.setdefault((f["rival"], g), {}).setdefault(f["dia"], np.zeros(6))
            x += [f["pts"], f["reb"], f["ast"], f["tri"], f["min"], 1]
    series, liga = {}, {}
    for (rival, g), dias in crudo.items():
        orden = sorted(dias)
        series[rival, g] = (orden, np.cumsum([dias[d] for d in orden], axis=0))
        for d in orden:
            liga.setdefault(g, {}).setdefault(d, np.zeros(6))
            liga[g][d] = liga[g][d] + dias[d]
    for g, dias in liga.items():
        orden = sorted(dias)
        liga[g] = (orden, np.cumsum([dias[d] for d in orden], axis=0))
    columnas = {"pts": 0, "reb": 1, "ast": 2, "tri": 3}

    def ultimos(serie, dia, cuantos):
        orden, suma = serie
        i = bisect_left(orden, dia)
        if i < 10:
            return None
        return suma[i - 1] - (suma[i - 1 - cuantos] if i > cuantos else 0)

    def factor(rival, j, mercado, dia):
        g = posiciones.get(j)
        if not g or (rival, g) not in series:
            return None
        a = ultimos(series[rival, g], dia, GRUPO_PARTIDOS)
        b = ultimos(liga[g], dia, GRUPO_PARTIDOS * 15)
        if a is None or b is None or not a[4] or not b[4]:
            return None
        cols = [columnas[s] for s in picks.MERCADOS[mercado]]
        base = sum(b[i] for i in cols) / b[4]
        return float(sum(a[i] for i in cols) / a[4] / base - 1) if base else None

    return factor


def anotar(db, hist, filas, dia):
    """Pone c["rival_pos"] (en %) a cada pick de jugador cuyo rival y posición se conocen."""
    ids, posiciones = {}, {}
    for equipo, jid, nombre, pos in db.execute("SELECT equipo,id,nombre,posicion FROM plantillas"):
        ids[equipo, clave(nombre)] = jid
        posiciones[jid] = pos
    factor = por_posicion(hist, posiciones)
    for fila in filas:
        for c in (fila.get("picks") or {}).get("lista", []):
            rival = fila["visita"] if c["equipo"] == fila["local"] else fila["local"]
            jid = ids.get((c["equipo"], clave(c["jugador"])))
            x = factor(rival, jid, c["mercado"], dia.isoformat()) if jid else None
            if x is not None:
                c["rival_pos"] = int(round(100 * x))
