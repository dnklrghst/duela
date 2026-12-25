"""Estadísticas estimadas de equipo para un partido: cruza lo que hace un equipo con lo que permite el rival.

Los coeficientes de parametros_equipo.json se ajustaron con 2025-26 y se probaron con 2026-27.
No toman en cuenta las bajas del día. No cambian la proyección del marcador.
"""
import csv
import io
import json
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np

RUTA = Path(__file__).parent / "parametros_equipo.json"
# columnas guardadas por equipo y partido
COLUMNAS = ("fgm", "fga", "tpm", "tpa", "fta", "reb", "oreb", "ast", "tov", "stl", "blk")
CSV_URL = ("https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
           "espn_nba_team_boxscores/team_box_%d.csv")
_CSV = {"reb": "total_rebounds", "oreb": "offensive_rebounds", "ast": "assists", "stl": "steals", "blk": "blocks",
        "fta": "free_throws_attempted", "fgm": "field_goals_made", "fga": "field_goals_attempted",
        "tpm": "three_point_field_goals_made", "tpa": "three_point_field_goals_attempted"}


def guardar(db, filas):
    """filas: (partido, equipo, *COLUMNAS)."""
    db.executemany("INSERT OR REPLACE INTO equipo_partido VALUES(%s)" % ",".join("?" * (2 + len(COLUMNAS))), filas)


def leer_resumen(pid, resumen):
    """Totales de equipo del resumen de un partido de ESPN."""
    filas = []
    for eq in resumen.get("boxscore", {}).get("teams", []):
        st = {s.get("name"): str(s.get("displayValue", "")) for s in eq.get("statistics", [])}
        try:
            fgm, fga = st["fieldGoalsMade-fieldGoalsAttempted"].split("-")
            tpm, tpa = st["threePointFieldGoalsMade-threePointFieldGoalsAttempted"].split("-")
            v = {"fgm": fgm, "fga": fga, "tpm": tpm, "tpa": tpa,
                 "fta": st["freeThrowsMade-freeThrowsAttempted"].split("-")[1], "reb": st["totalRebounds"],
                 "oreb": st["offensiveRebounds"], "ast": st["assists"], "stl": st["steals"], "blk": st["blocks"],
                 "tov": st.get("totalTurnovers") or st["turnovers"]}
            if int(v["fga"]) > 50:
                filas.append((pid, eq["team"]["abbreviation"]) + tuple(int(v[c]) for c in COLUMNAS))
        except (KeyError, ValueError, IndexError):
            continue
    return filas


def leer_csv(texto):
    filas = []
    for r in csv.DictReader(io.StringIO(texto)):
        try:
            v = {c: int(float(r[o])) for c, o in _CSV.items()}
            v["tov"] = int(float(r.get("total_turnovers") or r["turnovers"]))
            if v["fga"] > 50:
                filas.append((str(r["game_id"]), r["team_abbreviation"]) + tuple(v[c] for c in COLUMNAS))
        except (KeyError, ValueError, TypeError):
            continue
    return filas


def bajar_csv(temporada):
    pedido = Request(CSV_URL % temporada, headers={"User-Agent": "Mozilla/5.0 (Duela)"})
    with urlopen(pedido, timeout=90) as f:
        return f.read().decode("utf-8-sig")


def completar(db, temporada, bajar):
    """Llena los partidos de las dos últimas temporadas que no tienen totales de equipo. Devuelve cuántos faltan."""
    consulta = ("SELECT COUNT(*) FROM partidos WHERE estado='final' AND tipo IN (2,3,5) AND temporada=? "
                "AND id NOT IN (SELECT partido FROM equipo_partido)")
    faltan = 0
    for t in (temporada - 1, temporada):
        if db.execute(consulta, (t,)).fetchone()[0]:
            ids = {r[0] for r in db.execute("SELECT id FROM partidos WHERE temporada=?", (t,))}
            guardar(db, [f for f in leer_csv(bajar(t)) if f[0] in ids])
            db.commit()
            faltan += db.execute(consulta, (t,)).fetchone()[0]
    return faltan


def _valores(fila):
    v = dict(zip(COLUMNAS, fila))
    v["pos"] = v["fga"] + 0.44 * v["fta"] - v["oreb"] + v["tov"]
    v["fgp"] = 100 * v["fgm"] / v["fga"]
    return v


class Estimador:
    """Se arma una vez por actualización con lo anterior a `dia`."""

    def __init__(self, db, dia, p=None):
        self.p = p or json.loads(RUTA.read_text(encoding="utf-8"))
        self.claves = list(self.p["coef"])
        partidos = {}
        for fila in db.execute(
                "SELECT p.dia,p.id,e.equipo,p.local,p.visita,%s FROM equipo_partido e JOIN partidos p ON p.id=e.partido "
                "WHERE p.estado='final' AND p.tipo IN (2,3,5) AND p.dia<? ORDER BY p.dia,p.id"
                % ",".join("e." + c for c in COLUMNAS), (dia.isoformat(),)):
            d, pid, eq, local, visita = fila[:5]
            if eq in (local, visita):
                partidos.setdefault((d, pid, local, visita), {})[eq] = _valores(fila[5:])
        self.dia = dia.toordinal()
        self.hecho, todos = {}, []
        for (d, _, local, visita), lados in partidos.items():
            if len(lados) != 2:
                continue
            cuando = date.fromisoformat(d).toordinal()
            for eq, rival in ((local, visita), (visita, local)):
                x = np.array([lados[eq][c] for c in self.claves], float)
                self.hecho.setdefault((eq, "hace"), []).append((cuando, x))
                self.hecho.setdefault((rival, "permite"), []).append((cuando, x))
                todos.append(x)
        if len(todos) < 200:
            raise ValueError("faltan totales de equipo (%d)" % len(todos))
        self.liga = np.mean(todos[-2000:], axis=0)

    def _acumulado(self, clave):
        filas = self.hecho.get(clave, [])[-82:]
        if not filas:
            return None, 0.0
        peso = 0.5 ** ((self.dia - np.array([f[0] for f in filas])) / self.p["vida_media"])
        return peso @ np.stack([f[1] for f in filas]), float(peso.sum())

    def equipo(self, eq, rival, es_local):
        """{estadística: [estimado, lo que hace el equipo, lo que permite el rival]}."""
        s, n = self._acumulado((eq, "hace"))
        q, m = self._acumulado((rival, "permite"))
        if n <= 0 or m <= 0:
            return None
        k, liga = self.p["k"], self.liga
        propio = (s + k * liga) / (n + k) - liga
        contra = (q + k * liga) / (m + k) - liga
        salida = {}
        for i, c in enumerate(self.claves):
            c0, a, b, casa = self.p["coef"][c]
            v = liga[i] + c0 + a * propio[i] + b * contra[i] + casa * (1 if es_local else -1)
            salida[c] = [round(float(max(v, 0)), 1), round(float(s[i] / n), 1), round(float(q[i] / m), 1)]
        return salida

    def partido(self, local, visita):
        a, b = self.equipo(local, visita, True), self.equipo(visita, local, False)
        return {local: a, visita: b} if a and b else None


def resumen_para_pagina():
    p = json.loads(RUTA.read_text(encoding="utf-8"))
    return {k: p[k] for k in ("sd", "sd_total", "sd_puntos", "prueba", "partidos_prueba")}
