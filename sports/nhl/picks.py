"""NHL H7: jugadores de los partidos por jugarse. Lo usa pagina.py (no usa internet).

Sin líneas reales no hay picks (regla 3): lo que sale son CANDIDATOS sobre líneas de prueba, con el momio desde el
que convendrían. Solo entran bandas calibradas en H6. Se quitan los lesionados; los "día a día" se marcan y no son
candidatos. Lo proyectado se guarda antes del partido (tabla fotos_jugadores, no se puede cambiar) para H8.
"""
import json

from sports.nhl import probabilidad_jugadores as pj, proyecciones as pr

AJUSTES = {"pick_min": 0.70, "pick_max": 0.92, "picks_por_partido": 10}   # config.json, apartado "nhl"
DIFERENCIAS = ("tiros", "puntos", "bloqueos", "hits")
POR_STAT = 3     # para que no salgan diez candidatos de lo mismo
DIF_MIN = 0.35   # diferencia mínima contra su promedio, en desviaciones aproximadas

ESQUEMA = """
CREATE TABLE IF NOT EXISTS fotos_jugadores(partido TEXT, visto TEXT, datos TEXT, PRIMARY KEY(partido, visto));
CREATE TRIGGER IF NOT EXISTS fotos_jug_fijas BEFORE UPDATE ON fotos_jugadores
BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS fotos_jug_completas BEFORE DELETE ON fotos_jugadores
BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def preparar(dias):
    """(estado al día, ajustes de H5, probabilidades de H6)."""
    par = json.loads(pj.ej.PARAMETROS.read_text(encoding="utf-8"))
    prob = json.loads(pj.PARAMETROS.read_text(encoding="utf-8"))
    return pr.estado_actual(dias, par), par, prob


def calibradas(prob):
    """{mercado activo: [bandas en las que se puede confiar]}."""
    return {m: [b for b, x in prob["bandas"][m].items() if x["calibrado"]] for m, si in prob["usar"].items() if si}


def escalera(d, mu):
    """[probabilidad de más de 0, de más de 1, ...] hasta que ya casi no ocurre. Sirve para cualquier línea."""
    salida = []
    for k in range(70):
        p = round(pj.mas_y_empate(d, mu, k + 0.5)[0], 3)
        if p < 0.002:
            break
        salida.append(p)
    return salida


def candidatos(filas, buenas, conf):
    """filas = [(id, estadística, escalera)]. Lo más probable primero; máximo 2 por jugador y 3 por estadística."""
    posibles = []
    for pid, stat, esc in filas:
        opciones = []
        for linea in pj.LINEAS[stat]:
            mas = esc[int(linea)] if int(linea) < len(esc) else 0.0
            lado, p = ("mas", mas) if mas >= 0.5 else ("menos", 1 - mas)
            if (conf["pick_min"] <= p <= conf["pick_max"]
                    and pj.banda(p) in buenas.get(pj.nombre(stat, linea), ())):
                opciones.append({"id": pid, "stat": stat, "linea": linea, "lado": lado, "p": round(p, 3)})
        if opciones:  # una por estadística
            posibles.append(max(opciones, key=lambda c: c["p"]))
    salida, veces, de_stat = [], {}, {}
    # primero los "más de": los "menos de" de quien casi no produce dicen poco
    for c in sorted(posibles, key=lambda c: (c["lado"] != "mas", -c["p"], c["id"], c["stat"])):
        if (veces.get(c["id"], 0) < 2 and de_stat.get(c["stat"], 0) < POR_STAT
                and len(salida) < conf["picks_por_partido"]):
            veces[c["id"]] = veces.get(c["id"], 0) + 1
            de_stat[c["stat"]] = de_stat.get(c["stat"], 0) + 1
            salida.append(c)
    return salida


def diferencias(lista, cuantas=6):
    salida = []
    for x in lista:
        if x["duda"]:
            continue
        for stat in DIFERENCIAS:
            mu, prom = x["mu"][stat], x["prom"][stat]
            z = (mu - prom) / max(mu, prom, 0.5) ** 0.5
            if abs(z) >= DIF_MIN:
                salida.append((abs(z), x["id"], stat))
    return [{"id": i, "stat": s} for _, i, s in sorted(salida, reverse=True)[:cuantas]]


def corregida(esc, stat, correcciones):
    """Aplica las correcciones aprendidas (H8) a las líneas probadas, sin que una línea más alta salga más probable."""
    from sports.nhl.ventaja import corregir
    esc = list(esc)
    for linea in pj.LINEAS[stat]:
        d = correcciones.get(pj.nombre(stat, linea))
        if d and int(linea) < len(esc):
            esc[int(linea)] = round(corregir(esc[int(linea)], d), 3)
    for i in range(1, len(esc)):
        esc[i] = min(esc[i], esc[i - 1])
    return esc


def de_partido(estado, par, prob, juego, lados, bajas, conf, correcciones=None):
    """Lo de un partido. lados = los porteros que arma pagina.py; bajas = {equipo: [[nombre, pos, estado]]}."""
    local, visita = juego["local"], juego["visita"]
    correcciones = correcciones or {}
    lista, porteros, filas, fuera, confusos = [], {}, [], [], []
    for lado, equipo, rival in (("visita", visita, local), ("local", local, visita)):
        suyas = bajas.get(equipo, [])
        jugadores, dudosos = pj.de_equipo(estado, par, prob, equipo, rival, lado == "local", local, suyas)
        confusos += dudosos
        fuera += [[equipo, n, s] for n, _, s in suyas if s.lower() != "day-to-day"]
        for x in jugadores:
            j = estado.jugadores[x["id"]]
            fila = {"id": x["id"], "n": x["nombre"], "e": equipo, "duda": x["duda"], "min": round(x["minutos"], 1),
                    "min10": round(sum(f[-1] for f in j.rec) / len(j.rec) / 60, 1),
                    "mu": {k: round(x[k], 3) for k in pr.STATS},
                    "prom": {k: round(x["reciente"][k], 2) for k in pr.STATS},
                    "s": {k: corregida(escalera(prob["dist"][k], x[k]), k, correcciones) for k in pr.STATS}}
            lista.append(fila)
            if not x["duda"]:
                filas += [(x["id"], k, fila["s"][k]) for k in pr.STATS]
        anunciado = lados[lado]["anunciado"]
        for i, o in enumerate(lados[lado]["opciones"]):
            p = estado.porteros.get(o["id"])
            if p is None or o.get("baja"):
                continue
            mu = pr.atajadas(estado.portero(o["id"], equipo, rival, lado == "local"), par["atajadas"])
            porteros[o["id"]] = {"n": o["nombre"], "e": equipo, "mu": round(mu, 2),
                                 "s": {"atajadas": corregida(escalera(prob["dist"]["atajadas"], mu), "atajadas",
                                                          correcciones)}}
            # candidato de atajadas solo con portero confirmado
            if anunciado and anunciado["confirmado"] and anunciado["indice"] == i and len(p["rec"]) >= pr.MIN_PREVIOS:
                filas.append((o["id"], "atajadas", porteros[o["id"]]["s"]["atajadas"]))
    anotan = sorted((x for x in lista if x["s"]["goles"]), key=lambda x: -x["s"]["goles"][0])[:8]
    return {"lista": lista, "porteros": porteros, "candidatos": candidatos(filas, calibradas(prob), conf),
            "anotadores": [x["id"] for x in anotan], "diferencias": diferencias(lista),
            "fuera": fuera, "confusos": confusos}


def foto(db, partido, datos, ahora):
    """Guarda candidatos y proyecciones solo si cambiaron."""
    texto = json.dumps({"candidatos": datos["candidatos"],
                        "jugadores": {x["id"]: [x["e"], x["duda"], x["mu"]] for x in datos["lista"]},
                        "porteros": {i: [x["e"], x["mu"]] for i, x in datos["porteros"].items()}},
                       ensure_ascii=False, sort_keys=True)
    ultima = db.execute("SELECT datos FROM fotos_jugadores WHERE partido=? ORDER BY visto DESC LIMIT 1",
                        (partido,)).fetchone()
    if not ultima or ultima[0] != texto:
        db.execute("INSERT OR IGNORE INTO fotos_jugadores VALUES(?,?,?)",
                   (partido, ahora.isoformat(timespec="seconds"), texto))
