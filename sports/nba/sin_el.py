"""Con él y sin él: cómo le va al equipo cuando falta un titular y quién toma sus tiros y asistencias.

Es solo para mostrar. Se probó (30-dic-2026) usar la herencia para proyectar y casi no mejoraba, así que
ningún porcentaje cambia con esto."""
from sports.nba.proyeccion import clave

MIN_TITULAR = 24   # minutos promedio para que su ausencia valga la pena mostrarse
MIN_CON, MIN_SIN = 5, 3
SUBE_TIROS, SUBE_AST = 1.5, 1.0


def _media(v):
    return sum(v) / len(v)


def equipo(db, eq, temporada, fuera):
    """[{jugador, equipo, con, sin, tiros, asist}] para los titulares de `eq` cuyo nombre está en `fuera`."""
    juegos = db.execute(
        "SELECT id,local,pts_local,pts_visita FROM partidos WHERE estado='final' AND aviso='' AND tipo IN (2,3,5) "
        "AND temporada=? AND (local=? OR visita=?) ORDER BY dia,id", (temporada, eq, eq)).fetchall()
    marcador = {pid: (pl, pv) if local == eq else (pv, pl) for pid, local, pl, pv in juegos if pl is not None}
    orden = [j[0] for j in juegos if j[0] in marcador]
    jugo, nombres = {}, {}   # id -> {partido: (min, tiros, asistencias)}
    for pid, jid, nombre, mins, ast, fga in db.execute(
            "SELECT j.partido,j.id,j.nombre,j.min,j.ast,t.fga FROM jugadores j JOIN partidos p ON p.id=j.partido "
            "LEFT JOIN tiros t ON t.partido=j.partido AND t.id=j.id "
            "WHERE p.temporada=? AND j.equipo=? AND j.min>0", (temporada, eq)):
        if pid in marcador:
            jugo.setdefault(jid, {})[pid] = (mins, fga, ast)
            nombres[jid] = nombre
    buscados = {clave(n): n for n in fuera}
    ausentes = {clave(nombres[j]) for j in jugo} & set(buscados)
    salida = []
    for jid, suyos in jugo.items():
        if clave(nombres[jid]) not in ausentes or _media([x[0] for x in suyos.values()]) < MIN_TITULAR:
            continue
        desde = orden.index(next(p for p in orden if p in suyos))  # antes de llegar no cuenta como ausencia
        con = [p for p in orden[desde:] if p in suyos]
        sin = [p for p in orden[desde:] if p not in suyos]
        if len(con) < MIN_CON or len(sin) < MIN_SIN:
            continue

        def resumen(lista):
            m = [marcador[p] for p in lista]
            g = sum(a > b for a, b in m)
            return {"g": g, "p": len(m) - g, "favor": round(_media([a for a, _ in m]), 1),
                    "contra": round(_media([b for _, b in m]), 1)}

        def herederos(i, minimo):
            lista = []
            for otro, suyos_otro in jugo.items():
                if otro == jid or clave(nombres[otro]) in buscados:
                    continue
                a = [suyos_otro[p][i] for p in con if p in suyos_otro and suyos_otro[p][i] is not None]
                b = [suyos_otro[p][i] for p in sin if p in suyos_otro and suyos_otro[p][i] is not None]
                if len(a) >= 3 and len(b) >= 3 and _media(b) - _media(a) >= minimo:
                    lista.append({"jugador": nombres[otro], "con": round(_media(a), 1),
                                  "sin": round(_media(b), 1), "n": len(b)})
            return sorted(lista, key=lambda x: x["con"] - x["sin"])[:2]

        salida.append({"jugador": nombres[jid], "equipo": eq, "con": resumen(con), "sin": resumen(sin),
                       "tiros": herederos(1, SUBE_TIROS), "asist": herederos(2, SUBE_AST)})
    return salida


def partido(db, fila, temporada):
    salida = []
    for eq, lista in (fila.get("bajas") or {}).items():
        fuera = [b["jugador"] for b in lista if "out" in str(b.get("estado", "")).lower()]
        if fuera:
            salida += equipo(db, eq, temporada, fuera)
    return salida
