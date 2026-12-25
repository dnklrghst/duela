"""Fase 6: medir si hay ventaja. Guarda una foto de cada proyección antes del partido y la compara con lo que pasó.

Las fotos no se pueden modificar ni borrar (lo impide la base). Nada se llama "ventaja" sin pasar la compuerta:
al menos 200 casos, ganar en la primera mitad y, en la segunda (fuera de muestra), que aun el extremo bajo del
intervalo supere lo necesario para no perder a momio 1.91.
"""
import json
from datetime import datetime
from math import sqrt

from sports.nba.proyeccion import clave

EQUILIBRIO = 1 / 1.91
MINIMO_CASOS = 200

ESQUEMA = """
CREATE TABLE IF NOT EXISTS fotos(partido TEXT, creado TEXT, datos TEXT, PRIMARY KEY(partido, creado));
CREATE TRIGGER IF NOT EXISTS fotos_fijas BEFORE UPDATE ON fotos BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS fotos_completas BEFORE DELETE ON fotos BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def _antes_de_empezar(inicio, ahora):
    try:
        return ahora < datetime.fromisoformat(str(inicio).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return False


def foto_de(db, pid, fila, casa_margen):
    """Lo que se sabía del partido en este momento, en pequeño."""
    d, l, v = fila["duela"], fila["local"], fila["visita"]
    apertura = db.execute("SELECT detalle,total FROM lineas WHERE partido=? ORDER BY visto LIMIT 1", (pid,)).fetchone()
    estimado = fila.get("estimado") or {}
    return {
        "margen": d["margen"], "total": d["total"], "casa": casa_margen,
        "casa_total": (fila.get("linea") or {}).get("total"),
        "apertura": {"detalle": apertura[0], "total": apertura[1]} if apertura else None,
        "bajas": {e: sorted([x["jugador"], x["estado"]] for x in lista) for e, lista in (fila.get("bajas") or {}).items()},
        "peso_bajas": any(a["puntos"] <= -1.5 for lista in (d.get("ausentes") or {}).values() for a in lista),
        "seguidas": any(not (fila.get("descanso") or {}).get(e, {}).get("libres", 1) for e in (l, v)),
        "estimado": {e: {k: x[0] for k, x in estimado[e].items() if k in ("fgp", "tpm", "pos")} for e in estimado},
        "minutos": [[j["equipo"], j["jugador"], j["min"]]
                    for j in (fila.get("picks") or {}).get("jugadores", []) if j.get("min", 0) >= 28],
    }


def guardar(db, partidos, pagina, ahora, margen_mercado):
    for p, fila in zip(partidos, pagina):
        if p.get("estado") != "pre" or not p.get("id") or not fila.get("duela") or \
                not _antes_de_empezar(p.get("inicio"), ahora):
            continue
        fila_foto = dict(fila, local=p["local"], visita=p["visita"])
        nueva = foto_de(db, p["id"], fila_foto, margen_mercado(fila.get("linea"), p["local"], p["visita"]))
        previa = db.execute("SELECT datos FROM fotos WHERE partido=? ORDER BY creado DESC LIMIT 1", (p["id"],)).fetchone()
        texto = json.dumps(nueva, sort_keys=True)
        if not previa or previa[0] != texto:
            db.execute("INSERT OR IGNORE INTO fotos VALUES(?,?,?)", (p["id"], ahora.isoformat(timespec="seconds"), texto))
    db.commit()


def _fotos(db, pid):
    return [(c, json.loads(d)) for c, d in
            db.execute("SELECT creado,datos FROM fotos WHERE partido=? ORDER BY creado", (pid,))]


def cambios(db, pid):
    """Qué se movió entre las dos últimas fotos distintas."""
    f = _fotos(db, pid)
    if len(f) < 2:
        return None
    (_, a), (cuando, b) = f[-2], f[-1]
    bajas = []
    for eq in sorted(set(a["bajas"]) | set(b["bajas"])):
        antes, ahora = dict(a["bajas"].get(eq, [])), dict(b["bajas"].get(eq, []))
        for jug in sorted(set(antes) | set(ahora)):
            if antes.get(jug) != ahora.get(jug):
                bajas.append({"equipo": eq, "jugador": jug, "antes": antes.get(jug), "ahora": ahora.get(jug)})
    movio = abs(a["margen"] - b["margen"]) >= 0.5 or abs(a["total"] - b["total"]) >= 1
    movio_casa = a["casa"] != b["casa"] or a["casa_total"] != b["casa_total"]
    if not (bajas or movio or movio_casa):
        return None
    return {"cuando": cuando, "bajas": bajas[:8], "margen": [a["margen"], b["margen"]], "total": [a["total"], b["total"]],
            "casa": [a["casa"], b["casa"]], "casa_total": [a["casa_total"], b["casa_total"]]}


def _bajo(ganadas, n, z=1.96):
    """Extremo bajo del intervalo de Wilson."""
    if not n:
        return 0.0
    p = ganadas / n
    return (p + z * z / (2 * n) - z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def compuerta(resultados):
    """resultados: 1 ganó / 0 perdió, en orden de fecha."""
    n = len(resultados)
    if n < MINIMO_CASOS:
        return "en sombra"
    a, b = resultados[:n // 2], resultados[n // 2:]
    return "validada" if sum(a) / len(a) > EQUILIBRIO and _bajo(sum(b), len(b)) > EQUILIBRIO else "no pasa"


def _finales(db):
    return db.execute(
        "SELECT DISTINCT p.id,p.dia,p.local,p.visita,p.pts_local,p.pts_visita,p.cuartos_local FROM partidos p "
        "JOIN fotos f ON f.partido=p.id WHERE p.estado='final' ORDER BY p.dia,p.id").fetchall()


def medir(db):
    """Movimiento de la línea y aciertos por situación."""
    movimiento = {"hacia": 0, "contra": 0, "igual": 0}
    casos = {}
    for pid, _, _, _, pl, pv, _ in _finales(db):
        f = [x for _, x in _fotos(db, pid)]
        for mercado, duela, casa, real in (("Spread", "margen", "casa", pl - pv), ("Total", "total", "casa_total", pl + pv)):
            con = [x for x in f if x[casa] is not None]
            if not con:
                continue
            pub, cierre = con[0], con[-1]
            dif = pub[duela] - pub[casa]
            if abs(dif) >= 1 and len(f) > 1:
                paso = (cierre[casa] - pub[casa]) * (1 if dif > 0 else -1)
                movimiento["hacia" if paso > 0 else "contra" if paso < 0 else "igual"] += 1
            if dif == 0 or real == pub[casa]:
                continue
            gano = int((dif > 0) == (real > pub[casa]))
            grupos = ["Todos"]
            if abs(dif) >= (3 if mercado == "Spread" else 5):
                grupos.append("Duela se separa mucho")
            grupos.append("Con bajas de peso" if pub["peso_bajas"] else "Sin bajas de peso")
            if pub["seguidas"]:
                grupos.append("Alguien juega noches seguidas")
            for g in grupos:
                casos.setdefault((mercado, g), []).append(gano)
    situaciones = [{"mercado": m, "grupo": g, "n": len(r), "ganadas": sum(r), "estado": compuerta(r)}
                   for (m, g), r in sorted(casos.items())]
    return {"movimiento": movimiento, "situaciones": situaciones, "minimo": MINIMO_CASOS,
            "partidos": len(_finales(db))}


def autopsia(db, limite=10):
    """Por qué se separó el resultado de lo proyectado, en los últimos partidos terminados."""
    salida = []
    for pid, dia, local, visita, pl, pv, cuartos in reversed(_finales(db)[-limite:]):
        x = _fotos(db, pid)[-1][1]
        error = (pl - pv) - x["margen"]
        causas = []
        if len([c for c in (cuartos or "").split(",") if c]) > 4:
            causas.append("Hubo prórroga")
        if abs(pl - pv) >= 20:
            causas.append("Paliza: los titulares suelen descansar al final")
        reales = {r[0]: r[1:] for r in db.execute(
            "SELECT equipo,fgm,fga,tpm,fta,oreb,tov FROM equipo_partido WHERE partido=?", (pid,))}
        for eq, (fgm, fga, tpm, fta, oreb, tov) in sorted(reales.items()):
            e = x["estimado"].get(eq) or {}
            if "fgp" in e and fga and abs(100 * fgm / fga - e["fgp"]) >= 5:
                causas.append("%s tiró %.0f%% de campo (se esperaba %.0f%%)" % (eq, 100 * fgm / fga, e["fgp"]))
            if "tpm" in e and abs(tpm - e["tpm"]) >= 5:
                causas.append("%s metió %d triples (se esperaban %.0f)" % (eq, tpm, e["tpm"]))
            pos = fga + 0.44 * fta - oreb + tov
            if "pos" in e and abs(pos - e["pos"]) >= 7:
                causas.append("%s: ritmo de %.0f posesiones (se esperaban %.0f)" % (eq, pos, e["pos"]))
        jugaron = {(r[0], clave(r[1])): r[2] for r in db.execute(
            "SELECT equipo,nombre,min FROM jugadores WHERE partido=?", (pid,))}
        if jugaron:
            for eq, nombre, esperado in x["minutos"]:
                real = jugaron.get((eq, clave(nombre)), 0)
                if real < 0.6 * esperado:
                    causas.append("%s jugó %.0f min (se esperaban %.0f)" % (nombre, real, esperado))
        if not causas:
            causas.append("Quedó cerca" if abs(error) <= 7 else "Sin causa clara: variación normal")
        salida.append({"dia": dia, "local": local, "visita": visita, "marcador": [pv, pl],
                       "duela": [x["margen"], x["total"]], "error": round(error, 1),
                       "error_total": round(pl + pv - x["total"], 1), "causas": causas[:6]})
    return salida
