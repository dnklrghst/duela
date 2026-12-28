import shutil
import tempfile
import unittest
from pathlib import Path

from sports.nhl import historial, pagina as pg, picks, recolector as r, ventaja as v
from sports.nhl.tests.test_pagina import AHORA, historial_de_prueba, proximo


def casos(p, aciertos, fechas=20, por_fecha=20):
    return [("2027-01-%02d" % f, p, i < aciertos) for f in range(1, fechas + 1) for i in range(por_fecha)]


class Aprender(unittest.TestCase):
    def test_corrige_solo_con_casos_y_mejora(self):
        malo = casos(0.5, 15)   # decía 50% y salía 75%
        self.assertGreater(v.aprender({"a": malo}, v.AJUSTES)["a"], 0.3)
        self.assertEqual(v.aprender({"a": casos(0.5, 10)}, v.AJUSTES), {})            # ya cuadra
        self.assertEqual(v.aprender({"a": casos(0.5, 15, fechas=5)}, v.AJUSTES), {})  # pocas fechas
        self.assertLessEqual(v.desplazamiento(casos(0.1, 20)), v.TOPE)

    def test_compuerta(self):
        self.assertEqual(v.compuerta([("a", 1.0)] * 50), "en sombra")
        self.assertEqual(v.compuerta([(str(i // 10), 0.9) for i in range(300)]), "validada")
        self.assertEqual(v.compuerta([(str(i // 10), -1.0) for i in range(300)]), "no pasa")

    def test_correccion_no_desordena_las_lineas(self):
        e = picks.corregida([0.6, 0.55, 0.2], "tiros", {"tiros 2.5": 0.5, "tiros 1.5": -0.5})
        self.assertEqual(e, sorted(e, reverse=True))

    def test_puck_line_del_lado_correcto(self):
        linea = {"puck": 1.5, "total": 6, "momios": {"ml": [None, None], "puck": [1.4, 3.0], "total": [1.9, 1.9]}}
        o = v.opciones_de_linea(linea)
        self.assertEqual(o[0][1:4], ("puck_visita_-1.5", 0, 3.0))
        self.assertEqual(o[2][1], "total_6.0")


class Calificar(unittest.TestCase):
    def test_de_la_foto_al_resultado(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        historial_de_prueba(tmp)
        proximo(tmp)
        pg.generar(tmp, AHORA)
        self.assertEqual(v.medir(tmp)[0]["partidos"], 0)   # todavía no se juega
        # momios exagerados para que haya apuesta simulada; luego la línea de cierre se mueve
        for hora, local, visita in ((16, 400, 400), (23, 200, 800)):
            live = r.abrir(tmp)
            partido = {"id": "1", "temporada": 2027, "tipo": "R", "inicio": "2027-03-02T00:00Z", "local": "AAA",
                       "visita": "BBB", "estado": "pre", "goles_local": None, "goles_visita": None}
            linea = dict.fromkeys(r.CAMPOS)
            linea.update(casa="X", crudo="{}", ml_local=local, ml_visita=visita)
            cuando = AHORA.replace(hour=hora)
            r.guardar(live, [(partido, linea, {})], cuando)
            live.close()
            if hora == 16:
                pg.generar(tmp, cuando)
        db = historial.abrir(tmp)
        with db:
            db.execute("INSERT INTO partidos VALUES('n',2027,'R','2027-03-01','','AAA','BBB','final',4,1,'REG','')")
            for n, l, x in ((1, 2, 0), (2, 1, 1), (3, 1, 0)):
                db.execute("INSERT INTO periodos VALUES('n',2027,?,'REG',?,?,10,9)", (n, l, x))
        db.close()
        datos = v.medir(tmp)[0]
        self.assertEqual(datos["partidos"], 1)
        self.assertEqual(datos["mercados"]["moneyline"]["n"], 1)
        ganador = datos["apuestas"]["Ganador"]
        self.assertEqual((ganador["n"], ganador["con_cierre"], ganador["estado"]), (1, 1, "en sombra"))
        self.assertAlmostEqual(ganador["retorno"], 400.0)   # solo la local paga de más, a 5.00, y gana
        self.assertGreater(ganador["cierre"], 0)            # el cierre se movió hacia la local
        self.assertEqual(pg.generar(tmp, AHORA)["ventaja"]["partidos"], 1)
        # con otra foto de la línea ya movida, el movimiento se sigue contando desde la primera
        pg.generar(tmp, AHORA.replace(hour=23))
        ganador = v.medir(tmp)[0]["apuestas"]["Ganador"]
        self.assertEqual(ganador["con_cierre"], 1)
        self.assertGreater(ganador["cierre"], 0)


if __name__ == "__main__":
    unittest.main()
