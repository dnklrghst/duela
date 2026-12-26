import random
import unittest

from sports.nfl import proyecciones as pr


def jugador(pid, pos, **x):
    return dict(x, player_id=pid, position_group=pos)


def liga(semanas=8):
    azar, partidos, filas, equipos = random.Random(1), [], {}, {}
    for s in range(1, semanas + 1):
        g = "2024_%02d_A_B" % s
        partidos.append({"game_id": g, "season": 2024, "week": s, "gameday": "2024-09-%02d" % s, "home_team": "B",
                         "away_team": "A", "home_score": 24, "away_score": 17, "qb": {"A": "qa", "B": "qb"}})
        for e in ("A", "B"):
            n = azar.randint(5, 9)
            filas[(g, e)] = [
                jugador("q" + e.lower(), "QB", attempts=30, completions=20, passing_yards=230, carries=3,
                        rushing_yards=10),
                jugador("wr1" + e, "WR", targets=n, receptions=n - 2, receiving_yards=12 * n, receiving_tds=1),
                jugador("wr2" + e, "WR", targets=6, receptions=4, receiving_yards=45),
                jugador("rb" + e, "RB", carries=18, rushing_yards=80, targets=3, receptions=2, receiving_yards=12)]
            equipos[(g, e)] = (0.0, 22.0)
    return partidos, filas, equipos


class Proyecciones(unittest.TestCase):
    def correr(self, partidos, filas, equipos):
        salida = pr.recorrer(partidos, filas, equipos, pr.CFG, (2024,))[1]
        return {(p["game_id"], j): proy for p, _, j, proy, _ in salida}

    def test_no_usa_nada_de_la_semana_ni_de_despues(self):
        antes = self.correr(*liga())
        partidos, filas, equipos = liga()
        corte = 5
        for p in partidos:
            if p["week"] >= corte:
                p["home_score"] = 60
                for e in ("A", "B"):
                    for x in filas[(p["game_id"], e)]:
                        for k in x:
                            if k not in ("player_id", "position_group"):
                                x[k] *= 7
        despues = self.correr(partidos, filas, equipos)
        llaves = [k for k in antes if k[0] == "2024_%02d_A_B" % corte]
        self.assertEqual(len(llaves), 8)
        for k in llaves:
            self.assertEqual(antes[k], despues[k])

    def test_si_falta_un_receptor_los_demas_reciben_mas(self):
        partidos, filas, equipos = liga()
        estado = pr.recorrer(partidos, filas, equipos, pr.CFG)[0]
        todos = filas[("2024_01_A_B", "A")]
        con = estado.proyectar("A", "B", todos, "qa", 0, 22)
        sin = estado.proyectar("A", "B", [x for x in todos if x["player_id"] != "wr1A"], "qa", 0, 22)
        self.assertGreater(sin["wr2A"]["recepciones"], con["wr2A"]["recepciones"])
        self.assertGreater(sin["wr2A"]["td"], con["wr2A"]["td"])
        self.assertNotIn("yardas_pase", con["wr2A"])
        self.assertGreater(con["qa"]["yardas_pase"], 150)

    def test_el_qb_que_no_es_titular_no_se_proyecta(self):
        partidos, filas, equipos = liga()
        estado = pr.recorrer(partidos, filas, equipos, pr.CFG)[0]
        sale = estado.proyectar("A", "B", filas[("2024_01_A_B", "A")], "otro", 0, 22)
        self.assertNotIn("qa", sale)

    def test_anotar(self):
        uno, dos = pr.probabilidad_td(0.5)
        self.assertAlmostEqual(uno, 0.393, places=3)
        self.assertTrue(0 < dos < uno)


if __name__ == "__main__":
    unittest.main()
