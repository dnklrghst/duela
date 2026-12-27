import json
import unittest
from pathlib import Path

from sports.soccer.equipos import canonico

# Nombres reales que traían open-matchday (resultados y jugadores), Matches.csv y openfootball el 26 dic 2026
NOMBRES = json.loads((Path(__file__).parent / "nombres_fuentes.json").read_text(encoding="utf-8"))


class Equipos(unittest.TestCase):
    def test_ningun_nombre_queda_sin_emparejar(self):
        faltan = [(pais, fuente, n) for pais, fuentes in NOMBRES.items() for fuente, lista in fuentes.items()
                  for n in lista if not canonico(pais, n)[1]]
        self.assertEqual(faltan, [])

    def test_temporada_actual_un_nombre_por_club(self):
        for pais, fuentes in NOMBRES.items():
            oficiales = [canonico(pais, n)[0] for n in fuentes["open-matchday"]]
            self.assertEqual(len(oficiales), len(set(oficiales)), pais)
            de_jugadores = {canonico(pais, n)[0] for n in fuentes["jugadores"]}
            self.assertEqual(de_jugadores, set(oficiales), pais)

    def test_no_adivina(self):
        self.assertEqual(canonico("MEX", "Equipo Nuevo"), ("Equipo Nuevo", False))
        self.assertEqual(canonico("ARG", "Arsenal Sarandi")[0], "Arsenal Sarandí")
        self.assertEqual(canonico("ENG", "Arsenal FC")[0], "Arsenal")


if __name__ == "__main__":
    unittest.main()
