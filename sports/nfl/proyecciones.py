"""NFL picks P2: cuánto se espera de cada jugador = volumen del equipo x su parte x su eficiencia.

Se recorre semana por semana: todos los partidos de una semana se proyectan con lo anterior y después se
aprende de ellos. De la semana que se proyecta solo se usa quién está disponible y quién es el QB titular (se sabe
antes del partido) y el pronóstico del modelo de equipo. Las líneas de las casas no entran.
"""
import math
import sqlite3

from sports.nfl import ajustes
from sports.nfl import historial as h
from sports.nfl import modelo as m

MERCADOS = ("pases_intentos", "pases_completos", "yardas_pase", "td_pase", "intercepciones", "acarreos",
            "yardas_carrera", "recepciones", "yardas_recepcion", "yardas_carrera_recepcion")
OFENSIVA = {"QB", "RB", "FB", "WR", "TE"}
EQUIPO = ("att", "comp", "pyds", "ptd", "int", "tgt", "car", "ryds", "rtd")
LIGA = {"att": 34.0, "comp": 22.0, "pyds": 240.0, "ptd": 1.5, "int": 0.8, "tgt": 32.0, "car": 27.0, "ryds": 115.0,
        "rtd": 0.9}
# Punto de partida de quien tiene pocos datos: parte de los targets y acarreos, y eficiencia
PREVIO = {"QB": (0.0, 0.09, 6.0, 0.65, 4.3), "RB": (0.07, 0.25, 6.0, 0.76, 4.2), "FB": (0.03, 0.04, 6.0, 0.72, 3.5),
          "WR": (0.11, 0.005, 8.0, 0.63, 6.0), "TE": (0.08, 0.001, 7.4, 0.68, 4.0)}
CFG = {"vida_parte": 4, "vida_efic": 16, "vida_equipo": 8, "temporada": 0.6, "k_parte": 1.0, "k_rec": 40,
       "k_car": 80, "k_qb": 250, "reparto": 0.75, "rival": 0.6, "propio": 0.75, "permite": 0.25, "marg_car": 0.15,
       "marg_pase": 0.15, "k_td": 5, "td_base": -0.3, "td_punto": 0.12, "td_factor": 1.0}
CUANTOS_PREVIOS = (4, 6, 8, 12, 16)


def cargar_datos(raiz):
    """(partidos, {(partido, equipo): [filas]}). Incluye en cero a quien estuvo en el campo y no tocó el balón."""
    db = h.abrir(raiz)
    db.row_factory = sqlite3.Row
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='jugadores'").fetchone():
            raise FileNotFoundError("Faltan los datos de jugadores: corre primero Cargar_NFL.cmd.")
        qbs = dict(((g, e), q) for g, e, q in db.execute(
            "SELECT game_id,home_team,home_qb_id FROM partidos UNION ALL "
            "SELECT game_id,away_team,away_qb_id FROM partidos"))
        filas, nombres = {}, {}
        for x in db.execute("SELECT * FROM jugadores ORDER BY season,week"):
            x = dict(x)
            filas.setdefault((x["game_id"], x["team"]), []).append(x)
            nombres[(x["season"], x["team"], ajustes.nombre(x["player_display_name"]))] = (x["player_id"],
                                                                                           x["position_group"])
        partidos = m.cargar_partidos(db)
        snaps = {}
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='snaps'").fetchone():
            for s, w, t, n, pos, ataque, _ in db.execute("SELECT * FROM snaps"):
                if ataque > 0 and pos in OFENSIVA:
                    snaps.setdefault((s, w, t), []).append(n)
    finally:
        db.close()
    for p in partidos:
        p["margen"] = p["home_score"] - p["away_score"] if m.jugado(p) else None
        for equipo in (p["home_team"], p["away_team"]):
            p.setdefault("qb", {})[equipo] = qbs.get((p["game_id"], equipo))
            lista = filas.get((p["game_id"], equipo))
            if not lista:
                continue
            estan = {x["player_id"] for x in lista}
            for n in snaps.get((p["season"], p["week"], equipo), []):
                pid, pos = nombres.get((p["season"], equipo, n), (None, None))
                if pid and pid not in estan:
                    lista.append({"player_id": pid, "position_group": pos, "player_display_name": n})
                    estan.add(pid)
    return partidos, filas


def pronostico_equipos(raiz, partidos, par):
    """{(partido, equipo): (margen esperado, puntos esperados)} del modelo de equipo (con QB y lesiones),
    calculado antes de cada semana."""
    db = h.abrir(raiz)
    try:
        conf = par["modelo"]
        car = m.caracteristicas(partidos, m.cargar_jugadas(db, conf["limite_wp"]), conf)
        elo = m.elo(partidos, par["elo"])
        v = ajustes.variables(partidos, ajustes.datos(db), par["bajas"]["conf"])
    finally:
        db.close()
    salida = {}
    for p in partidos:
        g = p["game_id"]
        margen = ajustes.margen(elo[g], v[g], par["bajas"]["coef"])
        total = m.proyectar(car[g], par["coef"])[1]
        salida[(g, p["home_team"])] = (margen, (total + margen) / 2)
        salida[(g, p["away_team"])] = (-margen, (total - margen) / 2)
    return salida


def valores(x):
    """Lo que hizo el jugador, con los nombres de los mercados."""
    v = lambda c: x.get(c) or 0.0
    return {"pases_intentos": v("attempts"), "pases_completos": v("completions"), "yardas_pase": v("passing_yards"),
            "td_pase": v("passing_tds"), "intercepciones": v("passing_interceptions"), "acarreos": v("carries"),
            "yardas_carrera": v("rushing_yards"), "recepciones": v("receptions"),
            "yardas_recepcion": v("receiving_yards"),
            "yardas_carrera_recepcion": v("rushing_yards") + v("receiving_yards"),
            "anota": v("rushing_tds") + v("receiving_tds") + v("special_teams_tds") + v("def_tds")
            + v("fumble_recovery_tds")}


def del_equipo(lista):
    s = lambda c: sum(x.get(c) or 0.0 for x in lista)
    return {"att": s("attempts"), "comp": s("completions"), "pyds": s("passing_yards"), "ptd": s("passing_tds"),
            "int": s("passing_interceptions"), "tgt": s("targets"), "car": s("carries"),
            "ryds": s("rushing_yards"), "rtd": s("rushing_tds")}


class Jugador:
    __slots__ = ("temporada", "partes", "efic", "historia")

    def __init__(self):
        self.temporada = None
        self.partes = [0.0] * 3   # partidos, suma de parte de targets, suma de parte de acarreos
        self.efic = [0.0] * 12    # tgt, rec, yds rec, car, yds car, att, comp, yds pase, td pase, int, td car, td rec
        self.historia = []        # últimos partidos, para la referencia


class Estado:
    def __init__(self, cfg):
        self.c = cfg
        self.d_parte, self.d_efic, self.d_equipo = (0.5 ** (1 / cfg[k]) for k in
                                                    ("vida_parte", "vida_efic", "vida_equipo"))
        self.jugadores, self.ataque, self.defensa = {}, {}, {}
        self.temp = None

    # ---- equipo
    def _media(self, tabla, equipo):
        w, suma = tabla.get(equipo, (0.0, None))
        return {k: ((suma[k] if suma else 0.0) + 3 * LIGA[k]) / (w + 3) for k in EQUIPO}

    def _sumar_equipo(self, tabla, equipo, datos):
        w, suma = tabla.get(equipo, (0.0, {k: 0.0 for k in EQUIPO}))
        d = self.d_equipo
        tabla[equipo] = (w * d + 1, {k: suma[k] * d + datos[k] for k in EQUIPO})

    # ---- proyección
    def proyectar(self, equipo, rival, lista, qb, margen, puntos):
        """{jugador: {mercado: valor, "td": promedio de TD anotados, "base": historia, "pos": grupo}}."""
        c = self.c
        of, de = self._media(self.ataque, equipo), self._media(self.defensa, rival)
        vol = {k: max(0.0, LIGA[k] + c["propio"] * (of[k] - LIGA[k]) + c["permite"] * (de[k] - LIGA[k]))
               for k in ("att", "tgt", "car")}
        vol["car"] = max(10.0, vol["car"] + c["marg_car"] * margen)
        for k in ("att", "tgt"):
            vol[k] = max(15.0, vol[k] - c["marg_pase"] * margen)
        factor = lambda a, b: 1 + c["rival"] * ((de[a] / de[b]) / (LIGA[a] / LIGA[b]) - 1)
        f_ypa, f_comp, f_ypc = factor("pyds", "att"), factor("comp", "att"), factor("ryds", "car")
        f_int, f_ptd = factor("int", "att"), factor("ptd", "att")

        partes = {}
        for x in lista:
            pid, pos = x["player_id"], x.get("position_group")
            if pos not in PREVIO or (pos == "QB" and pid != qb):
                continue
            j = self.jugadores.get(pid) or Jugador()
            n, st, sc = j.partes
            pt, pc = PREVIO[pos][:2]
            partes[pid] = (j, pos, (st + c["k_parte"] * pt) / (n + c["k_parte"]),
                           (sc + c["k_parte"] * pc) / (n + c["k_parte"]))
        peso = {x["player_id"]: x.get("peso", 1.0) for x in lista}  # probabilidad de que juegue (en vivo)
        suma_t = sum(v[2] * peso[i] for i, v in partes.items()) or 1.0
        suma_c = sum(v[3] * peso[i] for i, v in partes.items()) or 1.0

        td_of = max(0.5, c["td_base"] + c["td_punto"] * puntos)
        frac_car = (of["rtd"] + LIGA["rtd"]) / (of["rtd"] + of["ptd"] + LIGA["rtd"] + LIGA["ptd"])
        salida = {}
        for pid, (j, pos, pt, pc) in partes.items():
            pt *= 1 - c["reparto"] + c["reparto"] / suma_t
            pc *= 1 - c["reparto"] + c["reparto"] / suma_c
            tgt, rec, yrec, car, ycar, att, comp, ypase, tdp, itc, tdc, tdr = j.efic
            _, _, pypt, pcatch, pypc = PREVIO[pos]
            k, kc, kq = c["k_rec"], c["k_car"], c["k_qb"]
            r = {"pos": pos, "base": j.historia}
            r["recepciones"] = vol["tgt"] * pt * (rec + k * pcatch) / (tgt + k) * f_comp
            r["yardas_recepcion"] = vol["tgt"] * pt * (yrec + k * pypt) / (tgt + k) * f_ypa
            r["acarreos"] = vol["car"] * pc
            r["yardas_carrera"] = r["acarreos"] * (ycar + kc * pypc) / (car + kc) * f_ypc
            r["yardas_carrera_recepcion"] = r["yardas_carrera"] + r["yardas_recepcion"]
            if pid == qb:
                a = vol["att"] * 0.97
                r["pases_intentos"] = a
                r["pases_completos"] = a * (comp + kq * 0.645) / (att + kq) * f_comp
                r["yardas_pase"] = a * (ypase + kq * 7.0) / (att + kq) * f_ypa
                r["td_pase"] = a * (tdp + kq * 0.044) / (att + kq) * f_ptd
                r["intercepciones"] = a * (itc + kq * 0.023) / (att + kq) * f_int
            # Parte de los TD: la de su volumen, corregida por los que de verdad ha anotado
            kt = c["k_td"]
            p_car = (tdc + kt * pc) / (car / max(LIGA["car"] * pc, 1e-9) * LIGA["rtd"] * pc + kt) if car else pc
            p_rec = (tdr + kt * pt) / (tgt / max(LIGA["tgt"] * pt, 1e-9) * LIGA["ptd"] * pt + kt) if tgt else pt
            r["td"] = c["td_factor"] * td_of * (frac_car * min(p_car, 0.8) + (1 - frac_car) * min(p_rec, 0.6))
            salida[pid] = r
        return salida

    # ---- aprender
    def aprender(self, equipo, rival, temporada, lista):
        datos = del_equipo(lista)
        self._sumar_equipo(self.ataque, equipo, datos)
        self._sumar_equipo(self.defensa, rival, datos)
        for x in lista:
            j = self.jugadores.get(x["player_id"])
            if j is None:
                j = self.jugadores[x["player_id"]] = Jugador()
            q = 1.0 if j.temporada in (None, temporada) else self.c["temporada"]
            j.temporada = temporada
            v = valores(x)
            d = self.d_parte * q
            parte_t = (x.get("targets") or 0.0) / datos["tgt"] if datos["tgt"] else 0.0
            parte_c = v["acarreos"] / datos["car"] if datos["car"] else 0.0
            j.partes = [j.partes[0] * d + 1, j.partes[1] * d + parte_t, j.partes[2] * d + parte_c]
            d = self.d_efic * q
            nuevo = (x.get("targets") or 0.0, v["recepciones"], v["yardas_recepcion"], v["acarreos"],
                     v["yardas_carrera"], v["pases_intentos"], v["pases_completos"], v["yardas_pase"], v["td_pase"],
                     v["intercepciones"], x.get("rushing_tds") or 0.0, x.get("receiving_tds") or 0.0)
            j.efic = [a * d + b for a, b in zip(j.efic, nuevo)]
            v["targets"] = x.get("targets") or 0.0
            j.historia = j.historia[-(max(CUANTOS_PREVIOS) - 1):] + [v]  # lista nueva: las ya entregadas no cambian


def recorrer(partidos, filas, equipos, cfg, evaluar=()):
    """(estado final, [(partido, equipo, jugador, proyección, lo que hizo)] de las temporadas `evaluar`)."""
    estado, salida = Estado(cfg), []
    for grupo in m.semanas([p for p in partidos if m.jugado(p)]):
        lados = [(p, e, r) for p in grupo for e, r in ((p["home_team"], p["away_team"]),
                                                       (p["away_team"], p["home_team"]))
                 if (p["game_id"], e) in filas]
        for p, equipo, rival in lados:
            if p["season"] not in evaluar:
                continue
            lista = filas[(p["game_id"], equipo)]
            margen, puntos = equipos[(p["game_id"], equipo)]
            proy = estado.proyectar(equipo, rival, lista, p["qb"][equipo], margen, puntos)
            for x in lista:
                if x["player_id"] in proy:
                    salida.append((p, equipo, x["player_id"], proy[x["player_id"]], valores(x)))
        for p, equipo, rival in lados:
            estado.aprender(equipo, rival, p["season"], filas[(p["game_id"], equipo)])
    return estado, salida


def cuenta(mercado, historia):
    """¿Este jugador entra en la prueba de este mercado? Solo se mira su pasado."""
    if len(historia) < 4:
        return False
    h = historia[-8:]
    media = lambda c: sum(x[c] for x in h) / len(h)
    if mercado in ("acarreos", "yardas_carrera"):
        return media("acarreos") >= 5
    if mercado in ("recepciones", "yardas_recepcion"):
        return media("targets") >= 3
    if mercado in ("yardas_carrera_recepcion", "anota"):
        return media("acarreos") >= 5 or media("targets") >= 3
    return media("pases_intentos") >= 10


def probabilidad_td(promedio):
    """(1 o más, 2 o más) con la distribución de Poisson."""
    cero = math.exp(-promedio)
    return 1 - cero, 1 - cero * (1 + promedio)
