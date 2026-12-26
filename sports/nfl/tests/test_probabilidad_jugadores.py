import json
import random
import unittest
from pathlib import Path

from sports.nfl import probabilidad_jugadores as pj

DIST = json.loads((Path(__file__).parent.parent / "distribuciones_jugadores.json").read_text(encoding="utf-8"))


class Probabilidades(unittest.TestCase):
    def test_suman_uno_y_solo_hay_empate_en_lineas_enteras(self):
        self.assertAlmostEqual(sum(pj.conteos(4.0, 0.0)), 1, places=6)
        self.assertAlmostEqual(sum(pj.conteos(4.0, 0.3)), 1, places=6)
        for mercado, mu in (("recepciones", 4.2), ("yardas_recepcion", 55.0), ("td_pase", 1.6)):
            mas, empate = pj.mas_y_empate(DIST, mercado, mu, 3.5)
            self.assertEqual(empate, 0)
            self.assertTrue(0 <= mas <= 1)
            mas4, empate4 = pj.mas_y_empate(DIST, mercado, mu, 4)
            self.assertLessEqual(mas4 + empate4, 1 + 1e-9)
        self.assertGreater(pj.mas_y_empate(DIST, "recepciones", 4.2, 4)[1], 0)

    def test_mas_proyeccion_mas_probabilidad(self):
        for mercado, bajo, alto, linea in (("yardas_pase", 180, 290, 224.5), ("acarreos", 8, 18, 12.5),
                                           ("yardas_carrera", 25, 85, 49.5)):
            self.assertGreater(pj.mas_y_empate(DIST, mercado, alto, linea)[0],
                               pj.mas_y_empate(DIST, mercado, bajo, linea)[0])

    def test_anotar(self):
        uno, dos = pj.anota(DIST, 0.5)
        self.assertTrue(0 <= dos <= uno < 1)
        self.assertGreater(pj.anota(DIST, 0.9)[0], uno)

    def test_la_calibracion_marca_lo_que_no_sale(self):
        azar = random.Random(1)
        dist = dict(pj.ajustar({"recepciones": [(4.0, azar.choice((2, 3, 4, 5, 6))) for _ in range(500)],
                                "anota": [(0.4, int(azar.random() < 0.3)) for _ in range(500)]}))
        historia = [{"recepciones": 4}] * 10
        cal = pj.calibrar(dist, {"recepciones": [(4.0, 0, historia)] * 300})  # siempre sale 0
        self.assertFalse(any(c["calibrado"] for c in cal["recepciones"].values()))
        self.assertAlmostEqual(pj.anota(dist, 0.4)[0], 0.3, delta=0.06)


if __name__ == "__main__":
    unittest.main()
