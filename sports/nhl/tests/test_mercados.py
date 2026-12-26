import json
import unittest

from sports.nhl import evaluar as ev, examen_mercados as ex, mercados as me
from sports.nhl.tests.test_modelo import PAR, liga

AJUSTES = json.loads(ex.PARAMETROS.read_text(encoding="utf-8"))
FACTORES = AJUSTES["factores"]
ENTRADA = {"total": 6.2, "dif": 0.6, "gana": 0.62, "extra_local": 0.52,
           "reparto": ((0.29, 0.36, 0.35), (0.30, 0.36, 0.34))}


def con_periodos():
    partidos = liga()
    for p in partidos:
        l, v = p["reg"]
        p["periodos"] = {1: (1, 1), 2: (1, 1), 3: (l - 2, v - 2)}
    return partidos


class Tablas(unittest.TestCase):
    def setUp(self):
        self.d = me.partido(ENTRADA, FACTORES)

    def test_suman_uno(self):
        for t in [self.d["reg"], self.d["final"]] + self.d["periodos"]:
            self.assertAlmostEqual(sum(map(sum, t)), 1)
        for nombre, probs in me.probabilidades(self.d).items():
            self.assertAlmostEqual(sum(probs), 1, msg=nombre)
            self.assertTrue(all(0 <= x <= 1 for x in probs), nombre)

    def test_respeta_total_y_ganador_de_h2(self):
        self.assertAlmostEqual(sum(me.esperados(self.d["final"])), 6.2, 2)
        self.assertAlmostEqual(me.probabilidades(self.d)["moneyline"][0], 0.62, 6)

    def test_los_periodos_suman_el_tiempo_regular(self):
        for lado in (0, 1):
            self.assertAlmostEqual(sum(me.esperados(t)[lado] for t in self.d["periodos"]),
                                   me.esperados(self.d["reg"])[lado], 2)

    def test_final_no_tiene_empates(self):
        self.assertEqual(sum(self.d["final"][i][i] for i in range(len(self.d["final"]))), 0)

    def test_hay_mas_empates_que_con_poisson(self):
        a, b = me.esperados(self.d["reg"])
        self.assertGreater(me.resultado(self.d["reg"])[1], me.resultado(me.matriz(a, b, [1.0], me.GOLES))[1])

    def test_resultado_pasado(self):
        p = {"marcador": (3, 2), "reg": (2, 2), "periodos": {1: (2, 0), 2: (0, 0), 3: (0, 2)}}
        r = me.pasado(p)
        self.assertEqual((r["moneyline"], r["tres_vias"], r["puck_local_-1.5"]), (0, 1, 1))
        self.assertEqual((r["total_5.5"], r["p1_puck_local_-1.5"], r["p2_tres_vias"]), (1, 0, 1))
        self.assertEqual(set(r), set(me.probabilidades(self.d)))


class Examen(unittest.TestCase):
    def test_no_mira_el_futuro(self):
        partidos = con_periodos()
        antes = me.entradas(partidos, PAR)
        primero = partidos[-20]["fecha"]
        despues = me.entradas(partidos[:-20] + [dict(p, reg=(9, 0), marcador=(9, 0),
                                                     periodos={1: (9, 0), 2: (0, 0), 3: (0, 0)})
                                                for p in partidos[-20:]], PAR)
        for p in partidos:
            if p["fecha"] <= primero:
                self.assertEqual(antes[p["id"]], despues[p["id"]])

    def test_partido_futuro_y_mercado_apagado(self):
        x = me.pronosticar(con_periodos(), PAR, AJUSTES, "AAA", "BBB", "2027-03-01")
        apagado = x["mercados"]["total_5.5"]
        self.assertFalse(apagado["activo"])
        self.assertEqual(apagado["prob"], tuple(AJUSTES["liga"]["total_5.5"]))
        self.assertTrue(x["mercados"]["moneyline"]["activo"])
        self.assertGreater(x["mercados"]["moneyline"]["prob"][0], 0.5)

    def test_solo_activa_lo_que_gana_y_esta_calibrado(self):
        fila = lambda bajo, bien: {"ic90": (bajo, 1), "calibrado": bien}
        res = {"mercados": {"a": fila(0.1, True), "b": fila(0.1, False), "c": fila(-0.1, True)}}
        self.assertEqual(ex.decidir(res), {"a": "Modelo", "b": "Liga", "c": "Liga"})

    def test_examen_e_informe(self):
        partidos = con_periodos()
        res = ex.examinar(partidos, PAR, AJUSTES, ev.NUEVA)
        self.assertIn("tres_vias", ex.informe(res, "Prueba"))
        control = ex.comprobar(partidos, PAR, me.entradas(partidos, PAR), FACTORES, partidos)
        self.assertIn("Poisson", ex.informe_control(control))


if __name__ == "__main__":
    unittest.main()
