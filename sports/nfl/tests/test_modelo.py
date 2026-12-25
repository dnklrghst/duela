import contextlib
import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from sports.nfl import evaluar as ev, historial as h, modelo as m

CONF = {"olvido": 0.95, "arrastre": 0.5, "penal_of": 60, "mult_def": 1.0, "limite_wp": 0.0}
ELO = {"k": 20, "arrastre": 0.6, "casa": 40}


def liga():
    """Liga inventada: A es mejor que B, B mejor que C, C mejor que D."""
    nivel = {"A": 0.2, "B": 0.1, "C": -0.1, "D": -0.2}
    cruces = ((("A", "B"), ("C", "D")), (("C", "A"), ("D", "B")), (("A", "D"), ("B", "C")))
    partidos, jugadas = [], {}
    for semana in range(1, 10):
        for local, visita in cruces[(semana - 1) % 3]:
            g = "%02d_%s_%s" % (semana, visita, local)
            dif = round(40 * (nivel[local] - nivel[visita]))
            partidos.append({"game_id": g, "season": 2016, "week": semana, "gameday": "2016-%02d-01" % semana,
                             "home_team": local, "away_team": visita, "home_score": 21 + dif, "away_score": 21,
                             "location": "Home", "spread_line": 0.0, "total_line": 42.0})
            jugadas[(g, local)] = (60 * nivel[local], 60)
            jugadas[(g, visita)] = (60 * nivel[visita], 60)
    return partidos, jugadas


def cambiar_desde(partidos, jugadas, fecha):
    """Arruina todo lo que pasó en esa fecha o después."""
    p2, j2 = copy.deepcopy(partidos), dict(jugadas)
    for p in p2:
        if p["gameday"] >= fecha:
            p["home_score"], p["away_score"] = 0, 90
            for t in (p["home_team"], p["away_team"]):
                j2[(p["game_id"], t)] = (999.0, 10)
    return p2, j2


class Modelo(unittest.TestCase):
    def test_no_usa_datos_del_futuro(self):
        partidos, jugadas = liga()
        p2, j2 = cambiar_desde(partidos, jugadas, "2016-05-01")
        antes, despues = m.caracteristicas(partidos, jugadas, CONF), m.caracteristicas(p2, j2, CONF)
        e1, e2 = m.elo(partidos, ELO), m.elo(p2, ELO)
        for p in partidos:
            if p["gameday"] <= "2016-05-01":
                self.assertEqual(antes[p["game_id"]], despues[p["game_id"]])
                self.assertEqual(e1[p["game_id"]], e2[p["game_id"]])
        self.assertNotEqual(antes[partidos[-1]["game_id"]], despues[partidos[-1]["game_id"]])

    def test_partido_aplazado_no_cuenta_antes_de_jugarse(self):
        partidos, jugadas = liga()
        partidos[0]["gameday"] = "2016-06-15"  # era de la semana 1
        p2 = copy.deepcopy(partidos)
        p2[0]["home_score"] = 99
        jugadas2 = {**jugadas, (p2[0]["game_id"], "A"): (999.0, 10)}
        antes, despues = m.caracteristicas(partidos, jugadas, CONF), m.caracteristicas(p2, jugadas2, CONF)
        e1, e2 = m.elo(partidos, ELO), m.elo(p2, ELO)
        for p in partidos[1:]:
            if p["week"] <= 6:
                self.assertEqual(antes[p["game_id"]], despues[p["game_id"]])
                self.assertEqual(e1[p["game_id"]], e2[p["game_id"]])

    def test_ordena_bien_a_los_equipos(self):
        partidos, jugadas = liga()
        c = m.caracteristicas(partidos, jugadas, CONF)
        e = m.elo(partidos, ELO)
        ultimo = next(p for p in partidos if p["week"] == 9 and p["home_team"] == "A")
        self.assertGreater(c[ultimo["game_id"]]["dif"], 0)
        self.assertGreater(e[ultimo["game_id"]], 0)

    def test_sede_neutral_sin_ventaja_de_casa(self):
        partidos, jugadas = liga()
        partidos[-1]["location"] = "Neutral"
        self.assertEqual(m.caracteristicas(partidos, jugadas, CONF)[partidos[-1]["game_id"]]["localia"], 0)

    def test_solo_cuenta_jugadas_utiles(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        with contextlib.closing(h.abrir(tmp)) as db:
            base = {"game_id": "g", "season": 2016, "posteam": "A", "play_type": "pass", "epa": 1.0, "wp": 0.5}
            casos = [{}, {"qb_spike": 1}, {"qb_kneel": 1}, {"two_point_attempt": 1}, {"play_type": "punt"},
                     {"wp": 0.99}, {"epa": None}]
            filas = [[{**base, **c, "play_id": i}.get(col) for col in h.JUGADAS] for i, c in enumerate(casos)]
            h.insertar(db, "jugadas", h.JUGADAS, filas)
            self.assertEqual(m.cargar_jugadas(db, 0.0)[("g", "A")], (2.0, 2))
            self.assertEqual(m.cargar_jugadas(db, 0.05)[("g", "A")], (1.0, 1))

    def test_regla_para_reemplazar_al_elo(self):
        fila = lambda error, bajo: {"error": error, "ic90": (bajo, 1.0)}
        res = {"margen": {"Modelo EPA": fila(9.0, -0.1), "Mezcla EPA+Elo": fila(10.0, -0.01)}}
        self.assertEqual(ev.decidir(res), "Elo")
        res["margen"]["Mezcla EPA+Elo"] = fila(10.0, 0.05)
        self.assertEqual(ev.decidir(res), "Mezcla EPA+Elo")

    def test_sin_historial_avisa(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        dicho = []
        self.assertEqual(ev.principal([], tmp, dicho.append), 1)
        self.assertIn("Cargar_NFL.cmd", dicho[-1])


if __name__ == "__main__":
    unittest.main()
