import unittest

from herramientas import probar_ligados as pl


class Ligados(unittest.TestCase):
    def test_detecta_los_que_van_juntos_y_los_sueltos(self):
        juegos = {}
        for n in range(1200):
            sale = 0.5 if n % 2 else -0.5          # A y B salen siempre igual
            otro = 0.5 if (n // 2) % 2 else -0.5   # C no tiene que ver
            juegos[("2026-%04d" % (n // 4), "X", str(n))] = {
                ("a", "pts"): ("X", "más", sale), ("b", "pts"): ("X", "más", sale), ("c", "reb"): ("X", "más", otro)}
        texto = "\n".join(pl.reporte(pl.parejas(juegos)))
        self.assertRegex(texto, r"Compañeros +pts y pts +mismo lado +VAN JUNTOS +\+25\.0")
        self.assertRegex(texto, r"Compañeros +pts y reb +mismo lado +CASI SUELTOS")


if __name__ == "__main__":
    unittest.main()
