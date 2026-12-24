"""Cuartos y mitades.

Reparte la proyección del partido (la de la fase 2, sin cambiarla) entre los cuatro cuartos usando:
 - el perfil de la liga por cuarto (y cómo se reparte la ventaja, que recoge el efecto del marcador),
 - el efecto propio de cada equipo (puntos, o ritmo y eficiencia de la tabla `periodos`),
 - la rotación por cuarto (tabla `minutos`) con quienes sí juegan hoy.
Los dos últimos solo se usan si superaron la prueba (parametros_cuartos.json).
La suma de los cuatro cuartos más la prórroga esperada es exactamente el marcador proyectado.
"""
import json
from datetime import date
from math import erf, exp, sqrt
from pathlib import Path

import numpy as np

RUTA = Path(__file__).parent / "parametros_cuartos.json"
# Valores de arranque: reparto de la ventaja parejo y sin efectos de equipo.
BASE = {"modo": "liga", "vida_media": 180, "k": 80, "k_ritmo": 80, "k_efic": 160, "beta_rotacion": 0.0,
        "a": [0.25] * 4, "h": [0.0] * 4, "d": [0.0] * 4}
MEZCLA_POS = 0.44  # fracción de tiros libres que termina una posesión (convención habitual)


def leer_parametros():
    try:
        return dict(BASE, **json.loads(RUTA.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return dict(BASE, sin_calibrar=True)


def cargar(db):
    """Partidos terminados con marcador por cuarto, y lo que haya de `periodos` y `minutos`."""
    juegos = {}
    for r in db.execute("SELECT id,dia,temporada,local,visita,cuartos_local,cuartos_visita FROM partidos "
                        "WHERE estado='final' AND tipo IN (2,3,5) AND aviso='' ORDER BY dia,id"):
        ql, qv = [[int(x) for x in c.split(",") if x] for c in r[5:7]]
        if len(ql) < 4 or len(qv) < 4:
            continue
        juegos[r[0]] = {"id": r[0], "dia": date.fromisoformat(r[1]), "temp": r[2], "local": r[3], "visita": r[4],
                        "q": np.array([ql[:4], qv[:4]], float),
                        "extra": float(sum(ql[4:]) + sum(qv[4:])), "prorroga": len(ql) > 4,
                        "per": {}, "min": {r[3]: {}, r[4]: {}}}
    for pid, eq, p, pts, tiros, libres, perd, reb in db.execute(
            "SELECT partido,equipo,periodo,pts,tiros,libres,perdidas,reb_of FROM periodos WHERE periodo<=4"):
        j = juegos.get(pid)
        if j and eq in (j["local"], j["visita"]):
            lado = 0 if eq == j["local"] else 1
            j["per"][(lado, p - 1)] = (pts, tiros + MEZCLA_POS * libres - reb + perd)
    for pid, eq, jid, p, seg in db.execute(
            "SELECT m.partido,j.equipo,m.id,m.periodo,m.segundos FROM minutos m "
            "JOIN jugadores j ON j.partido=m.partido AND j.id=m.id WHERE m.periodo<=4"):
        j = juegos.get(pid)
        if j and eq in j["min"]:
            j["min"][eq].setdefault(jid, [0.0] * 4)[p - 1] += seg
    return list(juegos.values())


def periodos_fiables(j):
    """La jugada por jugada solo se usa si sus puntos coinciden con el marcador oficial."""
    if len(j["per"]) != 8:
        return False
    return all(abs(j["per"][(l, q)][0] - j["q"][l, q]) <= 2 and j["per"][(l, q)][1] > 5
               for l in (0, 1) for q in range(4))


class Estado:
    """Lo que se sabe antes de un partido. Se alimenta en orden de fecha."""

    def __init__(self, vida_media):
        self.vida = vida_media
        self.liga = np.zeros((2, 4))          # puntos por lado y cuarto
        self.n = 0
        self.liga_pos, self.liga_pts, self.np = np.zeros(4), np.zeros(4), 0
        self.eq = {}                          # (equipo, 'of'|'def') -> [suma(3x4), peso(3), dia]
        self.rot = {}                         # jugador -> [segundos por cuarto ponderados, peso]
        self.prorrogas, self.extra = 0, 0.0

    def parte_total(self):
        t = self.liga.sum(axis=0)
        return t / t.sum() if t.sum() else np.full(4, 0.25)

    def reparto_pos(self):
        if not self.np:
            return np.full(4, 0.25), np.ones(4)
        pos = self.liga_pos / self.liga_pos.sum()
        ef = (self.liga_pts / self.liga_pos) / (self.liga_pts.sum() / self.liga_pos.sum())
        return pos, ef

    def _acumulado(self, clave, dia):
        r = self.eq.get(clave)
        if not r:
            return np.zeros((3, 4)), np.zeros(3)
        f = 0.5 ** ((dia - r[2]).days / self.vida)
        return r[0] * f, r[1] * f

    def _sumar(self, clave, dia, fila, valor):
        s, w = self._acumulado(clave, dia)
        s, w = s.copy(), w.copy()
        s[fila] += valor
        w[fila] += 1
        self.eq[clave] = [s, w, dia]

    def rasgos(self, local, visita, dia):
        """Para cada lado: (suma, peso) de su ataque y de la defensa rival. Forma: (2 lados, 2, 3x4), (2, 2, 3)."""
        s, w = np.zeros((2, 2, 3, 4)), np.zeros((2, 2, 3))
        for lado, (a, d) in enumerate(((local, visita), (visita, local))):
            s[lado, 0], w[lado, 0] = self._acumulado((a, "of"), dia)
            s[lado, 1], w[lado, 1] = self._acumulado((d, "def"), dia)
        return s, w

    def rotacion(self, participacion, valores):
        """Fuerza del equipo en cada cuarto (respecto a su promedio) según quién suele estar en cancha."""
        if not participacion:
            return np.zeros(4)
        s = np.array([part * self._perfil(j) for j, part in participacion.items()])
        total = s.sum(axis=0)
        s = 5 * s / np.where(total > 0, total, 1)
        v = np.array([valores.get(j, 0.0) for j in participacion]) @ s
        return v - v.mean()

    def _perfil(self, jid):
        r = self.rot.get(jid)
        if not r or r[0].sum() <= 0:
            return np.full(4, 0.25)
        # con poca muestra se acerca al reparto parejo
        return (r[0] + 720 * 0.25) / (r[0].sum() + 720)

    def agregar(self, j):
        dia, q = j["dia"], j["q"]
        parte = self.parte_total()
        if self.n >= 50:                      # sin perfil de liga todavía no hay con qué comparar
            for lado, eq in enumerate((j["local"], j["visita"])):
                rival = j["visita"] if lado == 0 else j["local"]
                res = q[lado] - parte * q[lado].sum()
                self._sumar((eq, "of"), dia, 0, res)
                self._sumar((rival, "def"), dia, 0, res)
        if periodos_fiables(j):
            if self.np >= 50:
                pos_liga, ef_liga = self.reparto_pos()
                for lado, eq in enumerate((j["local"], j["visita"])):
                    rival = j["visita"] if lado == 0 else j["local"]
                    pos = np.array([j["per"][(lado, c)][1] for c in range(4)])
                    pts = np.array([j["per"][(lado, c)][0] for c in range(4)], float)
                    ritmo = (pos / pos.sum()) / pos_liga - 1
                    efic = (pts / pos) / (pts.sum() / pos.sum()) / ef_liga - 1
                    for fila, valor in ((1, ritmo), (2, efic)):
                        self._sumar((eq, "of"), dia, fila, valor)
                        self._sumar((rival, "def"), dia, fila, valor)
            for c in range(4):
                self.liga_pos[c] += j["per"][(0, c)][1] + j["per"][(1, c)][1]
                self.liga_pts[c] += j["per"][(0, c)][0] + j["per"][(1, c)][0]
            self.np += 1
        for jug in j["min"].values():
            for jid, seg in jug.items():
                r = self.rot.get(jid, [np.zeros(4), 0.0])
                self.rot[jid] = [r[0] * 0.95 + np.array(seg), r[1] * 0.95 + 1]
        self.liga += q
        self.n += 1
        self.prorrogas += j["prorroga"]
        self.extra += j["extra"]


def efectos(s, w, modo, p, puntos, parte):
    """Puntos que cada cuarto sube o baja por los equipos. s: (...,2 lados,2,3,4). Cada lado suma cero."""
    if modo == "equipo":
        return (s[..., 0, :] / (w[..., 0, None] + p["k"])).sum(axis=-2)
    if modo == "ritmo":
        rel = (s[..., 1, :] / (w[..., 1, None] + p["k_ritmo"])
               + s[..., 2, :] / (w[..., 2, None] + p["k_efic"])).sum(axis=-2)
        pts = rel * puntos[..., None] * parte[..., None, :]
        return pts - pts.sum(axis=-1, keepdims=True) * parte[..., None, :]
    return np.zeros(s.shape[:-3] + (4,))


def medias(margen, total, b, parte, p):
    """Puntos por lado y cuarto según la liga. Suman exactamente el total y la ventaja en tiempo regular."""
    margen, total, b = np.asarray(margen)[..., None], np.asarray(total)[..., None], np.asarray(b)[..., None]
    m = np.array(p["a"]) * margen + np.array(p["h"]) + np.array(p["d"]) * b
    m = m + (margen - m.sum(axis=-1, keepdims=True)) / 4
    t = parte * total
    return np.stack([(t + m) / 2, (t - m) / 2], axis=-2)


def normal(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


class Cuartos:
    """Para la página: se arma una vez por actualización con todo lo anterior a `dia`."""

    def __init__(self, db, dia, p=None):
        self.p = p or leer_parametros()
        juegos = [j for j in cargar(db) if j["dia"] < dia]
        if len(juegos) < 200:
            raise ValueError("pocos partidos con marcador por cuarto")
        self.estado, self.dia, self.juegos = Estado(self.p["vida_media"]), dia, juegos
        for j in juegos:
            self.estado.agregar(j)
        if "cov" in self.p:
            self.cov, self.sigma_reg = np.array(self.p["cov"]), self.p["sigma_reg"]
        else:  # sin calibrar: variación observada alrededor del promedio de la liga
            q = np.array([j["q"].ravel() for j in juegos])
            self.cov = np.cov(q.T)
            self.sigma_reg = float(np.std(q[:, :4].sum(1) - q[:, 4:].sum(1)))

    def historial(self, equipo):
        """Lo que ha hecho el equipo en cada cuarto esta temporada (descriptivo, no es la proyección)."""
        temporada = self.dia.year + 1 if self.dia.month >= 9 else self.dia.year
        dif, pos, mias, suyas, n, m = np.zeros(4), np.zeros(4), np.zeros(4), np.zeros(4), 0, 0
        pos_rival = np.zeros(4)
        for j in self.juegos:
            if j["temp"] != temporada or equipo not in (j["local"], j["visita"]):
                continue
            yo = 0 if equipo == j["local"] else 1
            dif += j["q"][yo] - j["q"][1 - yo]
            n += 1
            if periodos_fiables(j):
                for c in range(4):
                    pos[c] += j["per"][(yo, c)][1]
                    pos_rival[c] += j["per"][(1 - yo, c)][1]
                    mias[c] += j["per"][(yo, c)][0]
                    suyas[c] += j["per"][(1 - yo, c)][0]
                m += 1
        if not n:
            return None
        lista = lambda x: [round(float(v), 1) for v in x]  # noqa: E731
        r = {"partidos": n, "dif": lista(dif / n)}
        if m:  # ritmo = posesiones por 48 minutos
            r.update(ritmo=lista((pos + pos_rival) / 2 / m * 4), ataque=lista(100 * mias / pos),
                     defensa=lista(100 * suyas / pos_rival))
        return r

    def tramos(self, local, visita, pts_local, pts_visita, b, rep_local, rep_visita, valores):
        e, p = self.estado, self.p
        margen, total = pts_local - pts_visita, pts_local + pts_visita
        base = p.get("norma_ot", 0.9)
        p_ot = p.get("frec_ot", e.prorrogas / e.n) * exp(-margen ** 2 / (2 * self.sigma_reg ** 2)) / base
        pts_ot = p.get("pts_ot", e.extra / e.prorrogas if e.prorrogas else 22.0)
        reg = total - p_ot * pts_ot
        parte = e.parte_total()
        q = medias(margen, reg, b, parte, p)
        s, w = e.rasgos(local, visita, self.dia)
        q = q + efectos(s, w, p["modo"], p, q.sum(axis=-1), parte)
        if p["beta_rotacion"]:
            dif = p["beta_rotacion"] * (e.rotacion(rep_local, valores) - e.rotacion(rep_visita, valores))
            q = q + np.stack([dif / 2, -dif / 2])
        q = np.round(q, 1)

        def tramo(nombre, cols):
            l, v = float(q[0, cols].sum()), float(q[1, cols].sum())
            peso = np.zeros(8)
            peso[cols] = 1
            peso[[4 + c for c in cols]] = -1
            sd = sqrt(float(peso @ self.cov @ peso))
            gana = 1 - normal((0.5 - (l - v)) / sd)
            pierde = normal((-0.5 - (l - v)) / sd)
            gl, gv = round(100 * gana), round(100 * pierde)
            return {"t": nombre, "local": round(l, 1), "visita": round(v, 1), "margen": round(l - v, 1),
                    "total": round(l + v, 1), "gana_local": gl, "gana_visita": gv, "empate": 100 - gl - gv}

        if p.get("sin_calibrar"):
            perfil = "perfil de la liga (todavía sin probar)"
        else:
            perfil = {"liga": "perfil de la liga: el efecto por equipo no superó la prueba",
                      "equipo": "con el efecto de cada equipo por cuarto",
                      "ritmo": "con ritmo y eficiencia de cada equipo por cuarto"}[p["modo"]]
            perfil += " · rotación por cuarto " + ("incluida" if p["beta_rotacion"] else "desactivada (no mejoró)")
        return {"historial": {t: self.historial(t) for t in (visita, local)},
                "cuartos": [tramo("%dC" % (c + 1), [c]) for c in range(4)],
                "mitades": [tramo("1ª mitad", [0, 1]), tramo("2ª mitad", [2, 3])],
                "prorroga": {"prob": round(100 * p_ot, 1),
                             "local": round(pts_local - float(q[0].sum()), 1),
                             "visita": round(pts_visita - float(q[1].sum()), 1)},
                "nota": perfil}
