"""Proyección de partido: ratings de equipo + valor de los jugadores que van a jugar.

Ratings: ataque y defensa por equipo (regresión con contracción y peso reciente).
Jugadores: regresión sobre el margen según los minutos de quienes juegan (así pesan las bajas).
"""
from datetime import date
from math import erf, sqrt

import numpy as np

from sports.nba.contexto import SEDES

EQ = {e: i for i, e in enumerate(sorted(SEDES))}
# Probabilidad de jugar según el estado. Es un supuesto, no está calibrado.
PROB_JUGAR = {"out": 0.0, "doubtful": 0.2, "questionable": 0.55, "day-to-day": 0.6, "probable": 0.85}


def cargar(db):
    juegos = []
    for r in db.execute("SELECT id,dia,temporada,local,visita,pts_local,pts_visita FROM partidos WHERE estado='final' "
                        "AND tipo IN (2,3,5) AND aviso='' ORDER BY dia,id"):
        if r[3] in EQ and r[4] in EQ:
            juegos.append({"id": r[0], "dia": date.fromisoformat(r[1]), "temp": r[2], "local": r[3],
                           "visita": r[4], "pl": r[5], "pv": r[6], "jug": {r[3]: {}, r[4]: {}}})
    por_id = {j["id"]: j for j in juegos}
    for pid, eq, jid, nombre, mins, pts, reb, ast in db.execute(
            "SELECT partido,equipo,id,nombre,min,pts,reb,ast FROM jugadores WHERE min>0"):
        if pid in por_id and eq in por_id[pid]["jug"]:
            por_id[pid]["jug"][eq][jid] = (mins, nombre, pts + 0.7 * reb + 1.2 * ast)
    return juegos


def reparto(minutos):
    """{jugador: minutos esperados} -> participación que suma 5 (cinco en cancha)."""
    top = sorted(minutos.items(), key=lambda x: -x[1])[:11]
    total = sum(m for _, m in top)
    return {j: 5 * m / total for j, m in top} if total else {}


class Historia:
    """Lo que se sabe de cada jugador antes de un partido."""

    def __init__(self):
        self.mins, self.ultimo, self.dia_equipo, self.ids, self.prod = {}, {}, {}, {}, {}

    def esperados(self, jid):
        m = self.mins.get(jid)
        return sum(m) / len(m) if m else 12.0

    def agregar(self, j):
        for eq, jug in j["jug"].items():
            self.dia_equipo[eq] = j["dia"]
            for jid, (m, nombre, pr) in jug.items():
                a, b = self.prod.get(jid, (0.0, 0.0))
                self.prod[jid] = (a * 0.97 + pr, b * 0.97 + m)
                self.mins[jid] = (self.mins.get(jid, []) + [m])[-10:]
                self.ultimo[jid] = (eq, j["dia"], nombre)
                self.ids.setdefault(jid, len(self.ids))

    def produccion(self, jid):
        """Puntos+rebotes+asistencias ponderados por 36 min, contraído hacia un suplente."""
        a, b = self.prod.get(jid, (0.0, 0.0))
        return 36 * (a + 0.5 * 200) / (b + 200)

    def seguidos(self, eq, dia):
        d = self.dia_equipo.get(eq)
        return 1.0 if d and (dia - d).days == 1 else 0.0


def resolver(X, y, pesos, castigo, previo=None):
    """Regresión con contracción hacia `previo` (cero si no se da)."""
    Xw = X * pesos[:, None]
    extra = 0 if previo is None else np.array(castigo) * previo
    return np.linalg.solve(X.T @ Xw + np.diag(castigo), Xw.T @ y + extra)


class Ajuste:
    """Ratings calculados solo con partidos anteriores a `dia`."""

    def __init__(self, juegos, hist, dia, p):
        n = len(juegos)
        w = np.array([0.5 ** ((dia - j["dia"]).days / p["vida_media"]) for j in juegos])
        # equipos: puntos = media + ataque propio - defensa rival +/- localía
        X = np.zeros((2 * n, 62))
        y = np.zeros(2 * n)
        for i, j in enumerate(juegos):
            for k, (a, d, pts, loc) in enumerate(((j["local"], j["visita"], j["pl"], 1),
                                                  (j["visita"], j["local"], j["pv"], -1))):
                f = 2 * i + k
                X[f, EQ[a]], X[f, 30 + EQ[d]], X[f, 60], X[f, 61], y[f] = 1, -1, loc, 1, pts
        self.eq = resolver(X, y, np.repeat(w, 2), [p["castigo_equipo"]] * 60 + [1e-6, 1e-6])
        # jugadores: margen = localía + valor de quienes juegan (local - visita)
        self.col = dict(hist.ids)
        P = np.zeros((n, len(self.col) + 1))
        for i, j in enumerate(juegos):
            for signo, lado in ((1, "local"), (-1, "visita")):
                for jid, s in reparto({k: v[0] for k, v in j["jug"][j[lado]].items()}).items():
                    P[i, self.col[jid]] += signo * s
            P[i, -1] = 1
        margen = np.array([j["pl"] - j["pv"] for j in juegos], float)
        wj = np.array([0.5 ** ((dia - j["dia"]).days / p["vida_media_jug"]) for j in juegos])
        previo = np.zeros(len(self.col) + 1)
        for jid, c in self.col.items():
            previo[c] = p.get("peso_produccion", 0) * (hist.produccion(jid) - 18)
        self.jug = resolver(P, margen, wj, [p["castigo_jugador"]] * len(self.col) + [1e-6], previo)

        # jugadores: cuánto suben o bajan el total respecto a lo que dicen los ratings de equipo
        resto = np.array([j["pl"] + j["pv"] - self.puntos(j["local"], j["visita"], 1)
                          - self.puntos(j["visita"], j["local"], -1) for j in juegos])
        self.tot_jug = resolver(np.abs(P), resto, wj, [p.get("castigo_total", 60)] * len(self.col) + [1e-6])

    def valor_total(self, participacion):
        return sum(s * self.tot_jug[self.col[j]] for j, s in participacion.items() if j in self.col)

    def puntos(self, a, d, loc):
        b = self.eq
        return b[61] + b[EQ[a]] - b[30 + EQ[d]] + loc * b[60]

    def valor(self, participacion):
        return sum(s * self.jug[self.col[j]] for j, s in participacion.items() if j in self.col)

    def base(self, local, visita, rep_l, rep_v):
        """(margen por equipos, margen por jugadores, total por equipos)."""
        a, b = self.puntos(local, visita, 1), self.puntos(visita, local, -1)
        return a - b, self.jug[-1] + self.valor(rep_l) - self.valor(rep_v), a + b


def ausentes_regulares(hist, ajuste, j, t, dia, minimo=20.0, dias=21):
    """Titulares habituales de `t` que no jugaron: [(jugador, margen que aportaban)]."""
    jugaron = j["jug"][t]
    base = {k: hist.esperados(k) for k in jugaron}
    v0 = ajuste.valor(reparto(base))
    salida = []
    for jid, (eq, ultimo, _nombre) in hist.ultimo.items():
        if eq != t or jid in jugaron or (dia - ultimo).days > dias:
            continue
        esp = hist.esperados(jid)
        if esp >= minimo:
            con = dict(base)
            con[jid] = esp
            salida.append((jid, ajuste.valor(reparto(con)) - v0))
    return salida


def recorrer(juegos, p, desde_temp):
    """Predice cada partido desde `desde_temp` usando solo el pasado. Reajusta cada 7 días."""
    hist, ajuste, hecho, filas = Historia(), None, None, []
    elo = {e: 1500.0 for e in EQ}
    temp = None
    previos, i = [], 0
    while i < len(juegos):
        dia = juegos[i]["dia"]
        hoy = []
        while i < len(juegos) and juegos[i]["dia"] == dia:
            hoy.append(juegos[i])
            i += 1
        if hoy[0]["temp"] != temp:
            temp = hoy[0]["temp"]
            elo = {e: 1500 + 0.75 * (r - 1500) for e, r in elo.items()}
        if temp >= desde_temp and previos and (hecho is None or (dia - hecho).days >= 7):
            ajuste, hecho = Ajuste(previos, hist, dia, p), dia
        for j in hoy:
            l, v = j["local"], j["visita"]
            dif = elo[l] - elo[v] + 70
            if temp >= desde_temp and ajuste:
                reps = [reparto({k: hist.esperados(k) for k in j["jug"][t]}) for t in (l, v)]
                me, mj, tot = ajuste.base(l, v, *reps)
                ult = previos[-300:]
                filas.append({"temp": temp, "dia": j["dia"], "local": l, "visita": v, "tj": ajuste.tot_jug[-1] + ajuste.valor_total(reps[0]) + ajuste.valor_total(reps[1]), "me": me, "mj": mj, "tot": tot,
                              "bl": hist.seguidos(l, dia), "bv": hist.seguidos(v, dia),
                              "aus_l": ausentes_regulares(hist, ajuste, j, l, dia),
                              "aus_v": ausentes_regulares(hist, ajuste, j, v, dia),
                              "margen": j["pl"] - j["pv"], "total": j["pl"] + j["pv"],
                              "elo": dif / 28, "media": sum(x["pl"] + x["pv"] for x in ult) / len(ult)})
            res = 1.0 if j["pl"] > j["pv"] else 0.0
            delta = 20 * (res - 1 / (1 + 10 ** (-dif / 400)))
            elo[l] += delta
            elo[v] -= delta
        for j in hoy:
            hist.agregar(j)
        previos += hoy
    return filas


def entradas(f, con_jugadores):
    cols = [f["me"], f["bl"], f["bv"], 1.0]
    return cols + ([f["mj"]] if con_jugadores else [])


def entradas_total(f):
    return [f["tot"], f["bl"] + f["bv"], f["tj"], 1.0]


def ajustar_mezcla(filas, con_jugadores):
    X = np.array([entradas(f, con_jugadores) for f in filas])
    y = np.array([f["margen"] for f in filas], float)
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    XT = np.array([entradas_total(f) for f in filas])
    ct = np.linalg.lstsq(XT, np.array([f["total"] for f in filas], float), rcond=None)[0]
    return {"margen": coef.tolist(), "total": ct.tolist(), "sigma": float(np.std(y - X @ coef))}


def predecir(f, mezcla, con_jugadores=True):
    m = float(np.dot(entradas(f, con_jugadores), mezcla["margen"]))
    t = float(np.dot(entradas_total(f), mezcla["total"]))
    return m, t


def prob(margen, sigma):
    return 0.5 * (1 + erf(margen / (sigma * sqrt(2))))


def medir(filas, margenes, totales, sigma):
    real = np.array([f["margen"] for f in filas], float)
    m = np.array(margenes)
    p = np.array([prob(x, sigma) for x in m])
    return {"partidos": len(filas), "acierto": round(100 * float(np.mean((m > 0) == (real > 0))), 1),
            "error_margen": round(float(np.mean(np.abs(m - real))), 2),
            "error_total": round(float(np.mean(np.abs(np.array(totales) - [f["total"] for f in filas]))), 2),
            "brier": round(float(np.mean((p - (real > 0)) ** 2)), 4)}


def calibrar_bajas(filas, mezcla, umbral=2.0, remuestras=300, semilla=1):
    """Compara cuánto pesan las bajas en el modelo contra lo que pasó de verdad.

    Para cada partido: residuo = margen real - margen proyectado (la proyección ya excluye a los ausentes).
    k es cuánto falta (positivo) o sobra (negativo) por cada punto que el modelo ya resta.
    Grupos: estrella (baja que resta >= umbral puntos) y resto.
    """
    coef = mezcla["margen"][4]
    y, zs, zr = [], [], []
    for f in filas:
        pred = float(np.dot(entradas(f, True), mezcla["margen"]))
        y.append(f["margen"] - pred)
        s = r = 0.0
        for signo, clave in ((-1.0, "aus_l"), (1.0, "aus_v")):
            for _jid, d in f.get(clave, []):
                pts = coef * d
                if abs(pts) >= umbral:
                    s += signo * pts
                else:
                    r += signo * pts
        zs.append(s)
        zr.append(r)
    y, zs, zr = np.array(y), np.array(zs), np.array(zr)
    X = np.column_stack([zs, zr, np.ones(len(y))])

    def ajustar(idx):
        return np.linalg.lstsq(X[idx], y[idx], rcond=None)[0]

    k = ajustar(np.arange(len(y)))
    rng = np.random.default_rng(semilla)
    muestras = np.array([ajustar(rng.integers(0, len(y), len(y))) for _ in range(remuestras)])
    out = {"partidos": len(y), "umbral": umbral}
    for i, nombre, z in ((0, "estrella", zs), (1, "resto", zr)):
        lo, hi = np.percentile(muestras[:, i], [5, 95])
        hay = z != 0
        out[nombre] = {"juegos": int(np.sum(hay)),
                       "punto_medio_resta": round(float(np.mean(np.abs(z[hay]))), 2) if np.any(hay) else 0.0,
                       "k": round(float(k[i]), 3), "ic90": [round(float(lo), 3), round(float(hi), 3)]}
    return out


def escala_sugerida(grupo, minimo_juegos=30):
    """(escala, explicación). Solo se mueve del 1.0 si hay muestra suficiente y el intervalo no incluye al cero."""
    if grupo["juegos"] < minimo_juegos:
        return 1.0, "pocos partidos con bajas (%d): no se toca" % grupo["juegos"]
    lo, hi = grupo["ic90"]
    if lo <= 0 <= hi:
        return 1.0, "el modelo ya pesa bien las bajas (el intervalo incluye 0): no se toca"
    return round(min(3.0, max(0.5, 1 + grupo["k"])), 2), "ajuste respaldado por los datos"
