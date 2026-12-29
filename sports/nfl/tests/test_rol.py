import unittest

from sports.nfl import picks


class Rol(unittest.TestCase):
    def test_suplente_baja_y_titular_sube_solo_en_mas_de_acarreos(self):
        suplente, titular = [{"acarreos": 6}] * 8, [{"acarreos": 18}] * 8
        self.assertLess(picks.por_rol(0.8, "acarreos", "más", suplente), 0.8)
        self.assertGreater(picks.por_rol(0.8, "acarreos", "más", titular), 0.8)
        self.assertEqual(picks.por_rol(0.8, "acarreos", "menos", suplente), 0.8)
        self.assertEqual(picks.por_rol(0.8, "recepciones", "más", suplente), 0.8)


if __name__ == "__main__":
    unittest.main()
