import json
import random
import unittest

from sports.nhl import evaluar_jugadores as ej, probabilidad_jugadores as pj, proyecciones as pr
from sports.nhl.tests.test_jugadores import PAR, temporada


class Distribuciones(unittest.TestCase):
    def setUp(self):
        azar = random.Random(1)
        self.casos = [(mu, sum(azar.random() < mu / 8 for _ in range(8)))
                      for mu in (azar.uniform(0.2, 4) for _ in range(6000))]

    def test_bajan_al_subir_la_linea_y_suben_con_la_proyeccion(self):
        for tipo in pj.TIPOS:
            d = pj.ajustar(tipo, self.casos)
            mas = [pj.mas_y_empate(d, 2.0, l)[0] for l in (0.5, 1.5, 2.5, 3.5)]
            self.assertEqual(mas, sorted(mas, reverse=True), tipo)
            self.assertTrue(0 < mas[-1] < mas[0] < 1, tipo)
            self.assertGreater(pj.mas_y_empate(d, 3.0, 1.5)[0], pj.mas_y_empate(d, 1.0, 1.5)[0], tipo)

    def test_linea_entera_puede_empatar(self):
        for tipo in pj.TIPOS:
            d = pj.ajustar(tipo, self.casos)
            mas, empate = pj.mas_y_empate(d, 2.0, 2)
            self.assertAlmostEqual(mas, pj.mas_y_empate(d, 2.0, 2.5)[0], msg=tipo)
            self.assertAlmostEqual(mas + empate, pj.mas_y_empate(d, 2.0, 1.5)[0], msg=tipo)
            self.assertGreater(empate, 0, tipo)

    def test_binomial_detecta_variacion_de_sobra(self):
        casos = [(2.0, y) for y in [0] * 6 + [8] * 2]
        self.assertGreater(pj.ajustar("binomial", casos)["extra"], 0.5)

    def test_elige_la_que_explica_mejor(self):
        casos = [(2.0, y) for y in [0] * 600 + [8] * 200]
        tipo, perdidas = pj.elegir(casos, casos, (0.5, 4.5))
        self.assertEqual(tipo, "empirica")
        self.assertEqual(set(perdidas), set(pj.TIPOS))


class Partidos(unittest.TestCase):
    def setUp(self):
        self.estado = pr.estado_actual(temporada(), PAR)
        self.prob = json.loads(pj.PARAMETROS.read_text(encoding="utf-8"))

    def test_probabilidades_de_un_equipo_y_del_portero(self):
        jugadores, confusos = pj.de_equipo(self.estado, PAR, self.prob, "AAA", "BBB", True, "AAA")
        self.assertEqual(confusos, [])
        a1 = jugadores[0]
        self.assertGreater(a1["p"]["tiros 1.5"][0], a1["p"]["tiros 3.5"][0])
        mu, p = pj.de_portero(self.estado, PAR, self.prob, "gBBB", "BBB", "AAA", True)
        self.assertGreater(mu, 0)
        self.assertGreater(p["atajadas 20.5"][0], p["atajadas 28.5"][0])

    def test_lesionado_fuera_dudoso_y_confuso(self):
        # en los datos de prueba a1 y a2 se llaman igual ("J. AAA"): solo la posición los separa
        fuera = pj.ids_fuera(self.estado, "AAA", [["Juan AAA", "C", "Out"]])
        self.assertEqual(fuera, ({"a1"}, set(), []))
        duda = pj.ids_fuera(self.estado, "AAA", [["Juan AAA", "D", "Day-To-Day"]])
        self.assertEqual(duda, (set(), {"a2"}, []))
        self.estado.jugadores["a2"].pos = "F"
        self.assertEqual(pj.ids_fuera(self.estado, "AAA", [["Juan AAA", "C", "Out"]]), (set(), set(), ["Juan AAA"]))
        self.assertEqual(pj.ids_fuera(self.estado, "AAA", [["Nadie Nuevo", "C", "Out"]]), (set(), set(), []))

    def test_guardado_completo(self):
        self.assertEqual(set(self.prob["dist"]), set(pj.LINEAS))
        mercados = {pj.nombre(k, l) for k, lineas in pj.LINEAS.items() for l in lineas}
        self.assertEqual(set(self.prob["usar"]), mercados)
        self.assertEqual(set(self.prob["bandas"]), mercados)


class Examen(unittest.TestCase):
    def test_de_principio_a_fin(self):
        casos = pj.recoger(temporada(), PAR)
        prob = {k: pj.ajustar("poisson", pj.pares(f, range(2025, 2026))) for k, f in casos.items()}
        res = pj.examinar(casos, prob, range(2025, 2026))
        self.assertIn("atajadas 24.5", pj.informe(res, "Prueba"))
        self.assertIn("calibrado", json.dumps(res["tiros 1.5"]["bandas"]))
        self.assertIn("Anotador", pj.informe_anotadores(pj.anotadores(casos, prob, range(2025, 2026))))


if __name__ == "__main__":
    unittest.main()
