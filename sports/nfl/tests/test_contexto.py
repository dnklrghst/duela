import unittest

from sports.nfl import picks


class Contexto(unittest.TestCase):
    def test_tendencia_de_jugadas(self):
        self.assertEqual(picks.tendencia([.3, .3, .3, .3, .6, .6]), 1)
        self.assertEqual(picks.tendencia([.7, .7, .7, .7, .4, .4]), -1)
        self.assertEqual(picks.tendencia([.5] * 6), 0)
        self.assertEqual(picks.tendencia([.2, .9]), 0)

    def test_viento_suplente_y_jugadas(self):
        x = {"yardas_recepcion": 100.0, "yardas_carrera": 20.0, "yardas_carrera_recepcion": 120.0}
        picks.ajustar_contexto(x, viento=20, suplente=True)
        self.assertAlmostEqual(x["yardas_recepcion"], 100 * .87 * .95)
        self.assertAlmostEqual(x["yardas_carrera_recepcion"], 20 + x["yardas_recepcion"])
        y = {"acarreos": 10.0}
        picks.ajustar_contexto(y, viento=5, snaps=1)
        self.assertAlmostEqual(y["acarreos"], 11.0)


if __name__ == "__main__":
    unittest.main()
