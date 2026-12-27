"""Soccer S8: candidatos de cada partido. Lo usa pagina.py (no usa internet).

Sin línea y momio reales no hay picks (regla 3): son CANDIDATOS sobre líneas de prueba, con el momio desde el que
convendrían. Esquinas y goles: solo mercados activos. Jugadores: solo porcentajes calibrados en S7 y solo "más de".
Se guarda una foto antes del partido (tabla fotos_candidatos, no se puede cambiar) para calificar después.
"""
import json
import math

from sports.soccer import jugadores as jg, probabilidad_jugadores as pj

AJUSTES = {"pick_min": 0.70, "pick_max": 0.92, "jugador_min": 0.50, "picks_partido": 6, "picks_jugador": 8,
           "min_minutos": 45, "margen_momio": 0.05}   # config.json, apartado "soccer"
POR_STAT = 3

ESQUEMA = """
CREATE TABLE IF NOT EXISTS fotos_candidatos(partido TEXT, visto TEXT, datos TEXT, PRIMARY KEY(partido, visto));
CREATE TRIGGER IF NOT EXISTS fotos_cand_fijas BEFORE UPDATE ON fotos_candidatos
BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS fotos_cand_completas BEFORE DELETE ON fotos_candidatos
BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def corregir(p, d):
    """Corrección aprendida en S9 (la misma cuenta que la página)."""
    return 1 / (1 + math.exp(-(math.log(p / (1 - p)) + d))) if d and 0 < p < 1 else p


def desde(p, conf):
    return round((1 + conf["margen_momio"]) / p, 2)


def de_equipos(partido, liga, correcciones, conf):
    """(candidatos de esquinas y goles, motivos por los que algo está bloqueado). liga = datos['ligas'][x]."""
    if partido["nuevos"]:
        return [], ["Sin candidatos: casi no hay historial de %s." % ", ".join(partido["nuevos"])]
    salida, motivos = [], []
    for que, dist, pre in (("esq", "de", "esq "), ("goles", "dg", "")):   # esquinas primero
        if que == "esq" and liga.get("aviso"):
            motivos.append("Sin candidatos de esquinas: en esta liga Duela se está equivocando de nivel.")
            continue
        if not partido.get(dist):
            continue
        for quien in ("total", "local", "visita"):
            tipo = "total" if quien == "total" else "equipo"
            opciones = []
            for mercado in liga.get(que, []):
                t, linea = mercado.split()
                linea = float(linea)
                if t != tipo:
                    continue
                mas = corregir(min(max(1 - sum(partido[dist][quien][:int(linea) + 1]), 0.0), 1.0),
                               correcciones.get(pre + mercado))
                lado, p = ("mas", mas) if mas >= 0.5 else ("menos", 1 - mas)
                if conf["pick_min"] <= p <= conf["pick_max"]:
                    opciones.append({"que": que, "quien": quien, "linea": linea, "lado": lado, "p": round(p, 3),
                                     "desde": desde(p, conf)})
            if opciones:   # uno por equipo y total: primero los "más de", y de esos el más probable
                salida.append(max(opciones, key=lambda c: (c["lado"] == "mas", c["p"])))
    salida.sort(key=lambda c: (c["que"] != "esq", c["lado"] != "mas", -c["p"]))
    return salida[:conf["picks_partido"]], motivos


def probabilidades(libro, liga, lista, rival, en_casa, par, par_proy, dudosos=()):
    """Agrega a cada jugador de 'lista' (la de jugadores.proyectar) p = {mercado: probabilidad de más} calibradas."""
    dudosos = {jg.llano(n) for n in dudosos}
    for x in lista:
        y = libro.jugadores[(liga, x["id"])]
        res = pj.de_jugador(libro, liga, y, rival, en_casa, par, par_proy, x["t"])
        x["p"] = {k: round(p, 3) for k, (p, estado) in res.items() if estado == "calibrada"}
        x["duda"] = jg.llano(x["n"]) in dudosos
    return lista


def de_jugadores(jug, conf):
    """(candidatos, anotadores) de los dos equipos. jug = {"local": {"j": [...]}, "visita": {...}}."""
    posibles, anotan = [], []
    for lado in ("local", "visita"):
        for x in jug[lado]["j"]:
            # sin candidatos para dudosos, suplentes anunciados ni quien casi no juega
            if x["duda"] or x["t"] is False or x["m"] < conf["min_minutos"]:
                continue
            base = {"lado_equipo": lado, "id": x["id"], "n": x["n"]}
            if "goles 0.5" in x["p"]:
                p = x["p"]["goles 0.5"]
                anotan.append(dict(base, p=p, desde=desde(p, conf)))
            mejores = {}
            for mercado, p in x["p"].items():
                stat, linea = mercado.split()
                if conf["jugador_min"] <= p <= conf["pick_max"] and p > mejores.get(stat, {}).get("p", 0):
                    mejores[stat] = dict(base, stat=stat, linea=float(linea), p=p, desde=desde(p, conf))
            posibles += mejores.values()
    salida, veces, de_stat = [], {}, {}
    for c in sorted(posibles, key=lambda c: (-c["p"], c["n"], c["stat"])):
        if veces.get(c["id"], 0) < 2 and de_stat.get(c["stat"], 0) < POR_STAT and len(salida) < conf["picks_jugador"]:
            veces[c["id"]] = veces.get(c["id"], 0) + 1
            de_stat[c["stat"]] = de_stat.get(c["stat"], 0) + 1
            salida.append(c)
    return salida, sorted(anotan, key=lambda c: (-c["p"], c["n"]))[:8]


def foto(db, partido, datos, ahora):
    """Guarda solo si cambió. Se llama únicamente antes de que empiece el partido."""
    texto = json.dumps(datos, ensure_ascii=False, sort_keys=True)
    ultima = db.execute("SELECT datos FROM fotos_candidatos WHERE partido=? ORDER BY visto DESC LIMIT 1",
                        (partido,)).fetchone()
    if not ultima or ultima[0] != texto:
        db.execute("INSERT OR IGNORE INTO fotos_candidatos VALUES(?,?,?)",
                   (partido, ahora.isoformat(timespec="seconds"), texto))
