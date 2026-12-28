import unittest

from herramientas import probar_argumentos as pa


class Argumentos(unittest.TestCase):
    def test_veredicto(self):
        self.assertEqual(pa.veredicto(10, 0.6, [0.6, 0.6], 0.5), "POCOS CASOS")
        self.assertEqual(pa.veredicto(500, 0.52, [0.55, 0.54], 0.5), "AYUDA")
        self.assertEqual(pa.veredicto(500, 0.46, [0.49, 0.5], 0.5), "NO SUMA")
        self.assertEqual(pa.veredicto(500, 0.48, [0.55, 0.49], 0.5), "NO SE SABE")

    def test_diferencia_entre_favor_y_contra(self):
        favor = [(d, 0.1) for d in range(30)]
        contra = [(d, -0.1) for d in range(30)]
        dif, bajo, alto = pa.diferencia(favor, contra)
        self.assertAlmostEqual(dif, 0.2)
        self.assertAlmostEqual(bajo, 0.2)
        self.assertAlmostEqual(alto, 0.2)

    def test_noches_seguidas(self):
        sale = pa.argumentos_equipo({}, "A", "B", {"A": True, "B": False})
        self.assertIn(("margen", "Noches seguidas (spread)", -1), sale)


if __name__ == "__main__":
    unittest.main()
