"""Estadísticas de cada equipo en la temporada, con su lugar en la liga. Solo describe; no cambia la proyección."""

MENOR_ES_MEJOR = ("contra", "defensa")
CLAVES = ("pts", "contra", "ritmo", "ataque", "defensa", "reb", "ast", "triples")


def estadisticas(db, temporada, dia):
    """{equipo: {...}} con partidos de temporada regular y playoffs anteriores a `dia`."""
    filtro = "p.estado='final' AND p.tipo IN (2,3,5) AND p.aviso='' AND p.temporada=? AND p.dia<?"
    args = (temporada, dia.isoformat())
    equipos = {}

    def de(e):
        return equipos.setdefault(e, {"res": [], "pts": [], "contra": [], "reb": [], "ast": [], "triples": [],
                                      "of": [0, 0], "df": [0, 0], "pos": [0.0, 0]})

    for local, visita, pl, pv in db.execute(
            "SELECT local,visita,pts_local,pts_visita FROM partidos p WHERE " + filtro + " ORDER BY dia,id", args):
        for eq, a, b in ((local, pl, pv), (visita, pv, pl)):
            x = de(eq)
            x["pts"].append(a)
            x["contra"].append(b)
            x["res"].append(int(a > b))
    for eq, reb, ast, tri in db.execute(
            "SELECT j.equipo,SUM(j.reb),SUM(j.ast),SUM(j.triples) FROM jugadores j JOIN partidos p ON p.id=j.partido "
            "WHERE " + filtro + " GROUP BY j.partido,j.equipo", args):
        if eq in equipos:
            for clave, v in (("reb", reb), ("ast", ast), ("triples", tri)):
                equipos[eq][clave].append(v)
    juegos = {}
    for pid, eq, pts, pos, n in db.execute(
            "SELECT r.partido,r.equipo,SUM(r.pts),SUM(r.tiros+0.44*r.libres-r.reb_of+r.perdidas),COUNT(*) "
            "FROM periodos r JOIN partidos p ON p.id=r.partido WHERE r.periodo<=4 AND " + filtro +
            " GROUP BY r.partido,r.equipo", args):
        if n == 4 and pos and pos > 20:
            juegos.setdefault(pid, []).append((eq, pts, pos))
    for lados in juegos.values():
        if len(lados) != 2:
            continue
        for (eq, pts, pos), (_, pts_r, pos_r) in (lados, lados[::-1]):
            if eq in equipos:
                x = equipos[eq]
                x["of"][0] += pts
                x["of"][1] += pos
                x["df"][0] += pts_r
                x["df"][1] += pos_r
                x["pos"][0] += (pos + pos_r) / 2
                x["pos"][1] += 1
    media = lambda v: round(sum(v) / len(v), 1) if v else None  # noqa: E731
    salida = {}
    for eq, x in equipos.items():
        n = len(x["res"])
        salida[eq] = {"partidos": n, "ganados": sum(x["res"]), "perdidos": n - sum(x["res"]), "ultimos": x["res"][-5:],
                      "pts": media(x["pts"]), "contra": media(x["contra"]), "reb": media(x["reb"]),
                      "ast": media(x["ast"]), "triples": media(x["triples"]),
                      "ataque": round(100 * x["of"][0] / x["of"][1], 1) if x["of"][1] else None,
                      "defensa": round(100 * x["df"][0] / x["df"][1], 1) if x["df"][1] else None,
                      "ritmo": round(x["pos"][0] / x["pos"][1], 1) if x["pos"][1] else None, "lugar": {}}
    for clave in CLAVES:
        orden = sorted((e for e in salida if salida[e][clave] is not None),
                       key=lambda e: salida[e][clave], reverse=clave not in MENOR_ES_MEJOR)
        for i, e in enumerate(orden):
            salida[e]["lugar"][clave] = i + 1
    return salida
