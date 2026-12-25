import sqlite3
import unittest
from datetime import date, timedelta

from sports.nba import datos, estimado

PARAMETROS = {"vida_media": 30, "k": 15, "coef": {c: [0, 1, 1, 0] for c in ("pos", "fgp", "reb")}}


def fila(pid, equipo, reb):
    v = dict(fgm=40, fga=88, tpm=12, tpa=35, fta=22, reb=reb, oreb=10, ast=25, tov=13, stl=8, blk=5)
    return (pid, equipo) + tuple(v[c] for c in estimado.COLUMNAS)


class Estimado(unittest.TestCase):
    def test_lee_el_resumen_de_espn(self):
        st = {"fieldGoalsMade-fieldGoalsAttempted": "38-92", "threePointFieldGoalsMade-threePointFieldGoalsAttempted": "11-47",
              "freeThrowsMade-freeThrowsAttempted": "15-21", "totalRebounds": "36", "offensiveRebounds": "11",
              "assists": "26", "steals": "5", "blocks": "6", "turnovers": "10", "totalTurnovers": "10"}
        resumen = {"boxscore": {"teams": [{"team": {"abbreviation": "DET"},
                                           "statistics": [{"name": k, "displayValue": v} for k, v in st.items()]}]}}
        self.assertEqual(estimado.leer_resumen("1", resumen), [("1", "DET", 38, 92, 11, 47, 21, 36, 11, 26, 10, 5, 6)])

    def test_cuenta_lo_que_permite_el_rival(self):
        db = sqlite3.connect(":memory:")
        db.executescript(datos.ESQUEMA)
        equipos = ["BOS", "NY", "LAL", "MIA"]  # a MIA todos le sacan más rebotes
        for n in range(240):
            a, b = [(x, y) for x in equipos for y in equipos if x != y][n % 12]
            dia = (date(2026, 1, 1) + timedelta(days=n)).isoformat()
            db.execute("INSERT INTO partidos(id,dia,tipo,estado,local,visita) VALUES(?,?,2,'final',?,?)", (str(n), dia, a, b))
            estimado.guardar(db, [fila(str(n), a, 55 if b == "MIA" else 42), fila(str(n), b, 55 if a == "MIA" else 42)])
        e = estimado.Estimador(db, date(2027, 1, 1), PARAMETROS)
        self.assertGreater(e.equipo("BOS", "MIA", True)["reb"][0], e.equipo("BOS", "NY", True)["reb"][0] + 0.5)


if __name__ == "__main__":
    unittest.main()
