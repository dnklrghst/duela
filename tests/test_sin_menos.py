import unittest

from sports.nba import recomendar


class SinMenos(unittest.TestCase):
    def test_quita_menos_de_puntos_si_alguien_acaba_de_regresar(self):
        opciones = [{"tipo": "total", "lado": "menos"}, {"tipo": "total", "lado": "más"},
                    {"tipo": "equipo", "equipo": "DET", "lado": "menos"},
                    {"tipo": "equipo", "equipo": "ORL", "lado": "menos"},
                    {"tipo": "spread", "equipo": "ORL"}, {"tipo": "jugador", "lado": "menos"}]
        fila = {"regresa_hoy": [{"jugador": "X", "equipo": "DET"}]}
        quedan = recomendar.sin_menos(fila, opciones)
        self.assertEqual(quedan, [opciones[1], opciones[3], opciones[4], opciones[5]])
        self.assertEqual(recomendar.sin_menos({}, opciones), opciones)


if __name__ == "__main__":
    unittest.main()
