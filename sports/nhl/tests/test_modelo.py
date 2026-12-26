import json
import math
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from sports.nhl import evaluar as ev, historial, modelo as m

PAR = json.loads(ev.PARAMETROS.read_text(encoding="utf-8"))
CONF = PAR["modelo"]


def liga(dias=60, season=2027):
    """Cuatro equipos; AAA anota 4 y recibe 2, los demás empatan 3-3 y ganan en prórroga."""
    partidos = []
    for d in range(dias):
        fecha = (date(2026, 10, 1) + timedelta(days=2 * d)).isoformat()
        rival = ("BBB", "CCC", "DDD")[d % 3]
        otros = [e for e in ("BBB", "CCC", "DDD") if e != rival]
        for n, (l, v, reg, final) in enumerate((("AAA", rival, (4, 2), "REG"), (otros[0], otros[1], (3, 3), "OT"))):
            if d % 2:
                l, v, reg = v, l, reg[::-1]
            marcador = reg if final == "REG" else (reg[0] + d % 2, reg[1] + 1 - d % 2)
            partidos.append({"id": "%d-%03d-%d" % (season, d, n), "season": season, "tipo": "R", "fecha": fecha,
                             "local": l, "visita": v, "final": final, "marcador": marcador, "reg": reg,
                             "tiros": (30, 28), "vacia": (0, 0), "titular": ["g" + l, "g" + v],
                             "porteros": [("g" + l, 28, 28 - reg[1]), ("g" + v, 30, 30 - reg[0])]})
    return partidos


class Modelo(unittest.TestCase):
    def setUp(self):
        self.partidos = liga()
        self.estado = m.recorrer(self.partidos, CONF)[1]

    def test_el_equipo_fuerte_sale_arriba(self):
        x = self.estado.proyectar("AAA", "BBB", "2027-03-01")
        self.assertGreater(x["reg"][0], x["reg"][1])
        self.assertGreater(x["gana_local"], 0.5)
        self.assertGreater(x["vacia"][0], x["vacia"][1])  # el favorito mete más a portería vacía

    def test_el_empate_suma_exactamente_un_gol_al_final(self):
        x = self.estado.proyectar("BBB", "CCC", "2027-03-01")
        self.assertAlmostEqual(sum(x["final"]), sum(x["reg"]) + x["empate"])

    def test_no_mira_el_futuro_ni_el_mismo_dia(self):
        antes = m.recorrer(self.partidos, CONF)[0]
        cambiados = [dict(p) for p in self.partidos]
        for p in cambiados[-20:]:
            p["reg"] = p["marcador"] = (9, 0)
        despues = m.recorrer(cambiados, CONF)[0]
        primero_cambiado = cambiados[-20]["fecha"]
        for p in self.partidos:
            if p["fecha"] <= primero_cambiado:
                self.assertEqual(antes[p["id"]], despues[p["id"]])

    def test_portero(self):
        self.estado.porteros["muro"] = [60.0, 1000.0]
        normal = self.estado.proyectar("AAA", "BBB", "2027-03-01")
        con = self.estado.proyectar("AAA", "BBB", "2027-03-01", (None, "muro"))
        self.assertLess(con["base"][0], normal["base"][0])
        self.assertEqual(con["base"][1], normal["base"][1])

    def test_jugar_ayer_perjudica(self):
        normal = self.estado.proyectar("AAA", "BBB", "2027-03-01")
        self.estado.ultimo["AAA"] = "2027-02-28"
        cansado = self.estado.proyectar("AAA", "BBB", "2027-03-01")
        self.assertLess(cansado["base"][0], normal["base"][0])
        self.assertGreater(cansado["base"][1], normal["base"][1])

    def test_referencia_del_equipo_no_usa_el_propio_partido(self):
        ref = m.referencias(self.partidos[:2])
        self.assertEqual(ref[self.partidos[0]["id"]]["equipo"]["reg"], ref[self.partidos[0]["id"]]["liga"]["reg"])


class Examen(unittest.TestCase):
    def test_examen_completo_e_informe(self):
        res = ev.examinar(liga(), PAR, ev.NUEVA)
        self.assertEqual(res["partidos"], 120)
        self.assertIn("Qué se usa", ev.informe(res, "Prueba"))

    def test_curva_de_ganador(self):
        xs = [-1, -1, -1, -1, 1, 1, 1, 1]
        c0, c1 = ev.logistica_ajustada(xs, [0, 0, 0, 1, 1, 1, 1, 0])
        self.assertAlmostEqual(c0, 0, 6)
        self.assertAlmostEqual(c1, math.log(3), 6)

    def test_solo_se_activa_si_gana_a_todas_las_referencias(self):
        fila = lambda error, bajo: {"error": error, "mejora": 0.1, "ic90": (bajo, 0.2)}
        buena = {"Promedio de liga": fila(3, 0.01), "Elo": fila(2, 0.01), "Modelo": {"error": 1}}
        dudosa = {"Promedio de liga": fila(3, 0.01), "Elo": fila(2, -0.01), "Modelo": {"error": 1}}
        usar = ev.decidir({"equipo": buena, "total": dudosa, "margen": buena, "ganador": dudosa})
        self.assertEqual(usar, {"equipo": "Modelo", "total": "Elo", "margen": "Modelo", "ganador": "Elo"})

    def test_sin_historial_avisa_y_no_revienta(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        dichos = []
        self.assertEqual(ev.principal([], tmp, dichos.append), 1)
        self.assertIn("Cargar_NHL.cmd", dichos[0])
        db = historial.abrir(tmp)
        self.addCleanup(db.close)
        self.assertEqual(m.cargar_partidos(db), [])


if __name__ == "__main__":
    unittest.main()
