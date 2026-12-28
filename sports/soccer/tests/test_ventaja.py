import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from sports.soccer import historial, modelo as m, pagina, recolector as r, ventaja as v

JS = Path(__file__).resolve().parents[3] / "docs" / "soccer.js"
INICIO = "2026-12-20T20:00Z"


def montar(raiz, foto, resultado=(2, 1), lineas=(), visto="2026-12-20T10:00:00+00:00"):
    db = r.abrir(raiz)
    db.executescript(pagina.ESQUEMA_FOTOS)
    db.execute("INSERT INTO partidos(id,liga,inicio,local,visita,estado) VALUES('1','ENG1',?,'A','B','pre')", (INICIO,))
    db.execute("INSERT INTO fotos VALUES('1',?,?)", (visto, json.dumps(foto)))
    if lineas:
        db.execute("UPDATE partidos SET visto_antes=? WHERE id='1'", (lineas[-1][0],))
    for cuando, x in lineas:
        db.execute("INSERT INTO lineas(partido,visto,%s) VALUES(%s)" % (",".join(r.CAMPOS), ",".join("?" * 11)),
                   ["1", cuando] + [x.get(c) for c in r.CAMPOS])
    db.commit()
    db.close()
    if resultado:
        h = historial.abrir(raiz)
        h.execute("INSERT INTO partidos(liga,fecha,temporada,local,visita,goles_local,goles_visita,esquinas_local,"
                  "esquinas_visita) VALUES('ENG1','2026-12-20',2026,'A','B',?,?,7,5)", resultado)
        h.commit()
        h.close()


class Ventaja(unittest.TestCase):
    def test_califica_la_foto_anterior_y_simula_la_apuesta(self):
        linea = {"total": 2.5, "precio_over": 150, "precio_under": -180}
        cierre = dict(linea, precio_over=120, precio_under=-140)
        with tempfile.TemporaryDirectory() as raiz:
            montar(raiz, {"goles": [2.0, 1.2], "esq": [6.0, 4.0], "rho": 0.0},
                   lineas=[("2026-12-20T09:00:00+00:00", linea), ("2026-12-20T19:00:00+00:00", cierre)])
            res = v.medir(raiz)[0]
        self.assertEqual((res["partidos"], res["fotografiados"]), (1, 1))
        self.assertEqual(res["mercados"]["total 2.5"]["paso"], 100)
        self.assertEqual(res["mercados"]["esq total 11.5"]["paso"], 100)
        self.assertEqual(res["ligas"]["ENG1"]["esquinas"], {"n": 1, "esperado": 10.0, "real": 12.0})
        total = res["apuestas"]["Total"]
        self.assertEqual((total["n"], total["retorno"], total["estado"]), (1, 150.0, "en sombra"))
        self.assertGreater(total["cierre"], 0)  # la línea se movió hacia Duela

    def test_el_movimiento_cuenta_desde_la_primera_foto(self):
        linea = {"total": 2.5, "precio_over": 150, "precio_under": -180}
        cierre = dict(linea, precio_over=120, precio_under=-140)
        foto = {"goles": [2.0, 1.2], "esq": None, "rho": 0.0}
        with tempfile.TemporaryDirectory() as raiz:
            montar(raiz, foto, lineas=[("2026-12-20T09:00:00+00:00", linea), ("2026-12-20T19:00:00+00:00", cierre)])
            db = r.abrir(raiz)
            db.execute("INSERT INTO fotos VALUES('1','2026-12-20T19:00:00+00:00',?)", (json.dumps(foto),))
            db.commit()
            db.close()
            total = v.medir(raiz)[0]["apuestas"]["Total"]
        self.assertGreater(total["cierre"], 0)

    def test_sin_resultado_o_con_foto_tardia_no_califica(self):
        for resultado, visto, fotografiados in ((None, "2026-12-20T10:00:00+00:00", 1),
                                                ((1, 0), "2026-12-20T21:00:00+00:00", 0)):
            with tempfile.TemporaryDirectory() as raiz:
                montar(raiz, {"goles": [1.5, 1.0], "esq": None}, resultado, visto=visto)
                res = v.medir(raiz)[0]
            self.assertEqual((res["partidos"], res["fotografiados"]), (0, fotografiados))

    def test_handicap_entero_devuelve_y_cuartos_no_se_apuestan(self):
        self.assertEqual(v.ganancia("Hándicap", 0, -1.0, 1.9, 2, 1), 0.0)
        self.assertEqual(v.ganancia("Hándicap", 1, -1.5, 1.9, 2, 1), 1.9 - 1)
        self.assertEqual(v.ganancia("Total", 1, 2.0, 1.9, 2, 0), 0.0)
        linea = dict.fromkeys(r.CAMPOS)
        linea.update(handicap_local=-0.25, precio_handicap_local=-110, precio_handicap_visita=-110, total=2.25,
                     precio_over=-110, precio_under=-110)
        self.assertEqual(v.opciones(linea, m.matriz(1.5, 1.0)), {})

    def test_solo_corrige_si_mejora_en_partidos_nuevos(self):
        conf = {"aprender_casos": 200, "aprender_fechas": 15}
        fechas = [str(date(2026, 8, 1) + timedelta(7 * (i // 10))) for i in range(400)]
        sesgado = [(f, 0.5, i % 4 != 0) for i, f in enumerate(fechas)]      # decía 50%, pasó 75%
        parejo = [(f, 0.5, i % 2 == 0) for i, f in enumerate(fechas)]
        self.assertGreater(v.aprender({"x": sesgado}, conf)["x"], 0.4)
        self.assertEqual(v.aprender({"x": parejo}, conf), {})
        self.assertEqual(v.aprender({"x": sesgado[:100]}, conf), {})

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_la_pagina_corrige_igual(self):
        codigo = "const m=require(process.argv[1]);console.log(m.corregir(.4,.3))"
        x = subprocess.run(["node", "-e", codigo, str(JS)], capture_output=True, text=True, check=True).stdout
        self.assertAlmostEqual(float(x), v.corregir(0.4, 0.3))


if __name__ == "__main__":
    unittest.main()
