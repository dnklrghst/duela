"""Proyección de los partidos de la jornada."""
import json
import unicodedata
from pathlib import Path

from sports.nba import modelo as m
from sports.nba.cuartos import Cuartos

PARAMETROS = json.loads((Path(__file__).parent / "parametros.json").read_text(encoding="utf-8"))


def clave(nombre):
    t = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode().lower()
    partes = [x for x in t.replace(".", "").replace("'", "").split() if x not in ("jr", "sr", "ii", "iii", "iv")]
    return " ".join(partes)


# Corrección cuando falta un anotador: el modelo lo pesaba poco. Se ajustó con 2025-26 y se probó con 2026-27
# (mejoran puntos de equipo y total; el margen queda igual dentro del ruido).
ESTRELLA = {"pts": 20, "min": 28, "partidos": 15, "minimo_partidos": 10, "dias": 21,
            "margen": 0.93, "puntos": 1.12}


def anotadores(db, hist, dia):
    """Jugadores que hoy cuentan como anotador principal, mirando solo partidos anteriores a `dia`."""
    ultimos = {}
    for jid, pts, mins in db.execute(
            "SELECT j.id,j.pts,j.min FROM jugadores j JOIN partidos p ON p.id=j.partido "
            "WHERE j.min>0 AND p.estado='final' AND p.tipo IN (2,3,5) AND p.aviso='' AND p.dia<? ORDER BY p.dia,p.id",
            (dia.isoformat(),)):
        ultimos.setdefault(jid, []).append((pts, mins))
    salida = set()
    for jid, filas in ultimos.items():
        filas, u = filas[-ESTRELLA["partidos"]:], hist.ultimo.get(jid)
        if (u and (dia - u[1]).days <= ESTRELLA["dias"] and len(filas) >= ESTRELLA["minimo_partidos"]
                and sum(f[0] for f in filas) / len(filas) >= ESTRELLA["pts"]
                and sum(f[1] for f in filas) / len(filas) >= ESTRELLA["min"]):
            salida.add(jid)
    return salida


def corregir(margen, total, falta_local, falta_visita):
    """falta_*: anotadores principales ausentes (un dudoso cuenta por la probabilidad de no jugar)."""
    a, b = ESTRELLA["margen"], ESTRELLA["puntos"]
    return margen - a * (falta_local - falta_visita), total - (2 * b - a) * (falta_local + falta_visita)


class Proyector:
    def __init__(self, db, dia):
        juegos = [j for j in m.cargar(db) if j["dia"] < dia]
        if len(juegos) < 1000:
            raise ValueError("falta historial: ejecuta Cargar_historial.cmd")
        self.hist = m.Historia()
        for j in juegos:
            self.hist.agregar(j)
        self.ajuste = m.Ajuste(juegos, self.hist, dia, PARAMETROS["modelo"])
        self.dia = dia
        self.anotadores = anotadores(db, self.hist, dia)
        self.plantillas = {}
        for eq, jid, nombre in db.execute("SELECT equipo,id,nombre FROM plantillas"):
            self.plantillas.setdefault(eq, {})[jid] = nombre
        try:  # los cuartos nunca deben impedir la proyección del partido
            self.cuartos = Cuartos(db, dia)
        except Exception:
            self.cuartos = None

    def activos(self, equipo):
        """Jugadores de la plantilla que han jugado en el último año y sus minutos habituales."""
        sale = {}
        for jid in self.plantillas.get(equipo, {}):
            u = self.hist.ultimo.get(jid)
            if u and (self.dia - u[1]).days <= 400:
                sale[jid] = self.hist.esperados(jid)
        return sale

    def numeros(self, local, visita, rl, rv):
        aj = self.ajuste
        me, mj, tot = aj.base(local, visita, rl, rv)
        f = {"me": me, "mj": mj, "tot": tot, "bl": self.hist.seguidos(local, self.dia),
             "bv": self.hist.seguidos(visita, self.dia),
             "tj": aj.tot_jug[-1] + aj.valor_total(rl) + aj.valor_total(rv)}
        return m.predecir(f, PARAMETROS["mezcla"])

    def tramos(self, local, visita, pts_l, pts_v, hoy):
        if not getattr(self, "cuartos", None):
            return None
        try:
            valores = {j: float(self.ajuste.jug[c]) for j, c in self.ajuste.col.items()}
            b = self.hist.seguidos(local, self.dia) - self.hist.seguidos(visita, self.dia)
            return self.cuartos.tramos(local, visita, pts_l, pts_v, b, hoy[local], hoy[visita], valores)
        except Exception:
            return None

    def simulador(self, local, visita, sanos, prob, margen, total):
        """Lo necesario para que la página recalcule al quitar o poner jugadores, con la misma fórmula."""
        try:
            aj = self.ajuste

            def valor(v, j):
                return round(float(v[aj.col[j]]), 4) if j in aj.col else 0

            return {"cm": PARAMETROS["mezcla"]["margen"][4], "ct": PARAMETROS["mezcla"]["total"][2],
                    "m": round(margen, 3), "t": round(total, 3), "sigma": round(PARAMETROS["mezcla"]["sigma"], 3),
                    "am": ESTRELLA["margen"], "ap": ESTRELLA["puntos"],
                    "eq": {t: [[self.plantillas[t][j], round(v, 2), valor(aj.jug, j), valor(aj.tot_jug, j), prob[t][j], int(j in getattr(self, "anotadores", ()))]
                               for j, v in sanos[t].items()] for t in (local, visita)}}
        except Exception:  # el simulador nunca debe impedir la proyección
            return None

    def partido(self, local, visita, bajas):
        """bajas: {equipo: [{"jugador","estado"}]}. Devuelve None si faltan plantillas."""
        sanos = {t: self.activos(t) for t in (local, visita)}
        if not all(sanos.values()):
            return None
        hoy, detalle = {}, {}
        for t in (local, visita):
            estados = {clave(x["jugador"]): x["estado"].lower() for x in bajas.get(t, [])}
            prob = {j: m.PROB_JUGAR.get(estados.get(clave(self.plantillas[t][j]), ""), 1.0) for j in sanos[t]}
            hoy[t] = m.reparto({j: v * prob[j] for j, v in sanos[t].items() if prob[j] > 0})
            detalle[t] = prob
        rep = {t: m.reparto(sanos[t]) for t in sanos}
        margen, total = self.numeros(local, visita, hoy[local], hoy[visita])
        estrellas = getattr(self, "anotadores", set())
        falta = [sum(1 - p for j, p in detalle[t].items() if j in estrellas) for t in (local, visita)]
        margen, total = corregir(margen, total, *falta)
        margen_sano, total_sano = self.numeros(local, visita, rep[local], rep[visita])
        ausentes = {}
        for t in (local, visita):
            signo = 1 if t == local else -1
            lista = []
            for j, p in detalle[t].items():
                if p == 1 or j not in rep[t]:
                    continue
                sin = dict(rep, **{t: m.reparto({k: v for k, v in sanos[t].items() if k != j})})
                mm, _ = self.numeros(local, visita, sin[local], sin[visita])
                lista.append({"jugador": self.plantillas[t][j], "puntos": round((1 - p) * (signo * (mm - margen_sano) - (ESTRELLA["margen"] if j in estrellas else 0)), 1),
                              "prob": p})
            ausentes[t] = sorted(lista, key=lambda x: x["puntos"])
        sigma = PARAMETROS["mezcla"]["sigma"]
        pts_l, pts_v = round((total + margen) / 2, 1), round((total - margen) / 2, 1)
        return {"tramos": self.tramos(local, visita, pts_l, pts_v, hoy), "local": pts_l, "visita": pts_v,
                "margen": round(margen, 1), "total": round(total, 1), "prob_local": round(100 * m.prob(margen, sigma)),
                "margen_sin_bajas": round(margen_sano, 1), "total_sin_bajas": round(total_sano, 1),
                "ausentes": ausentes,
                "sim": self.simulador(local, visita, sanos, detalle, margen, total),
                "quinteto": {t: [self.plantillas[t][j] for j in sorted(hoy[t], key=lambda k: -hoy[t][k])[:5]]
                             for t in (local, visita)}}
