import csv
import gzip
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import util
from sports.nfl import historial as h, pagina, periodos as pe, probabilidades as pr
from sports.nfl.tests.test_historial import partidos, texto_csv
from sports.nfl.tests.test_pagina import AHORA, JUEGO, PAR, SCRIPT
from sports.nfl.tests.test_recolector import AHORA as AHORA_CARGA

PARP = json.loads(pe.PARAMETROS.read_text(encoding="utf-8"))
APUESTAS = [("local3", 0), ("visita3", 0), ("empate", 0)] + [
    (a, li) for a, ls in (("local", (-3.5, -3, 0, 7)), ("visita", (-7, 0, 2.5)), ("mas", (9.5, 10, 23.5)),
                          ("menos", (10, 41.5)), ("local_mas", (3, 6.5)), ("local_menos", (10,)),
                          ("visita_mas", (7,)), ("visita_menos", (3.5, 17))) for li in ls]


class Cuentas(unittest.TestCase):
    def test_partido_respeta_margen_total_y_cuadra_con_la_linea(self):
        margen = pr.distribucion(3, PAR["prob"]["margen"]["sigma"], PAR["prob"]["margen"]["pesos"])
        conj = pe.conjunta(margen, pr.distribucion(44, PAR["prob"]["total"]["sigma"], PAR["prob"]["total"]["pesos"], True),
                           PARP["pesos_equipo"])
        marg = pe.marginales(conj)
        for k in (-7, -3, 0, 3, 7):
            self.assertAlmostEqual(marg["margen"][k], margen[k], 3)
        local, visita = pe.medias(conj)
        self.assertAlmostEqual(local - visita, 3, delta=0.6)    # spread
        self.assertAlmostEqual(local + visita, 44, delta=0.8)   # total

    def test_cuartos_y_mitad_suman_el_partido(self):
        for fuente in pe.FUENTES:
            for centro_m, centro_t in ((3, 44), (-10.5, 51.5), (0, 37)):
                x = {q: pe.medias(c) for q, c in pe.todos(centro_m, centro_t, fuente, PAR["prob"], PARP).items()}
                for i in (0, 1):
                    self.assertAlmostEqual(sum(x[q][i] for q in ("c1", "c2", "c3", "c4")), x["p"][i], delta=0.02)
                    self.assertAlmostEqual(x["c1"][i] + x["c2"][i], x["m1"][i], delta=0.02)
                    self.assertAlmostEqual(x["c3"][i] + x["c4"][i], x["m2"][i], delta=0.02)

    def test_empates_y_marcadores_tipicos(self):
        cuarto = pe.marginales(pe.todos(0, 44, "linea", PAR["prob"], PARP)["c1"])
        self.assertGreater(cuarto["margen"][0], 0.15)
        self.assertGreater(cuarto["local"][7], 4 * cuarto["local"].get(5, 0))
        self.assertGreater(cuarto["local"][0], cuarto["local"][3])
        self.assertAlmostEqual(sum(pe.cuentas(cuarto, "local", -3)), 1, 6)

    def test_por_cuarto(self):
        acumulado = {1: (7, 0), 2: (10, 3), 3: (10, 10), 4: (17, 17), 5: (20, 17)}
        self.assertEqual(pe_puntos(acumulado, (20, 17)), [7, 0, 3, 3, 0, 7, 7, 7])
        self.assertIsNone(pe_puntos({1: (7, 0), 2: (10, 3), 4: (17, 17)}, (17, 17)))     # falta un cuarto
        self.assertIsNone(pe_puntos({q: acumulado[q] for q in (1, 2, 3, 4)}, (24, 17)))  # no cuadra


def pe_puntos(acumulado, final):
    return h.por_cuarto(acumulado, final)


class Carga(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bajadas = []

    def bajar(self, url, destino):
        anio = int(url.split("_")[-1].split(".")[0])
        self.bajadas.append(anio)
        filas = [{"game_id": "%d_01_OAK_STL" % anio, "play_id": str(q), "qtr": str(q), "total_home_score": str(5 * q),
                  "total_away_score": "17" if q == 4 else "0", "home_score": "20", "away_score": "17"}
                 for q in (1, 2, 3, 4)]
        destino.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(destino, "wt", encoding="utf-8", newline="") as f:
            f.write(texto_csv(h.JUGADAS + h.ACUMULADO + ("home_score", "away_score"), filas))

    def test_guarda_cuartos_y_rebaja_una_vez_lo_que_no_los_tenia(self):
        correr = lambda: h.cargar(self.tmp, AHORA_CARGA, lambda *a: None, lambda *a: partidos(), self.bajar)
        self.assertEqual(correr(), 0)
        db = h.abrir(self.tmp)
        fila = db.execute("SELECT h1,a1,h4,a4,final_h FROM periodos WHERE season=2020").fetchone()
        self.assertEqual(fila, (5, 0, 5, 17, 20))
        with db:  # como una base cargada antes de P6
            db.execute("DELETE FROM periodos_cargas WHERE season=2020")
        db.close()
        self.bajadas = []
        correr()
        self.assertEqual(self.bajadas, [2020, 2026])
        self.bajadas = []
        correr()
        self.assertEqual(self.bajadas, [2026])


class Pagina(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def generar(self, juegos):
        pagina.generar(self.tmp, AHORA, lambda *a: (juegos, []))
        return util.leer_json(self.tmp / "docs" / "nfl.json")

    def test_la_pagina_recibe_los_periodos_y_sin_linea_no_inventa(self):
        d = self.generar([JUEGO, {**JUEGO, "id": "10", "linea": None}])
        con, sin = (j["periodos"] for j in d["partidos"])
        self.assertEqual(sorted(con), ["duela", "linea"])
        self.assertEqual(sorted(sin), ["duela"])
        self.assertEqual(sorted(con["linea"]), sorted(("p",) + pe.PERIODOS))
        self.assertEqual(sorted(d["periodos_calibrado"]["c1"]), sorted(pe.MERCADOS))

    def test_si_fallan_los_periodos_los_partidos_salen(self):
        with mock.patch.object(pe, "PARAMETROS", self.tmp / "no_esta.json"):
            d = self.generar([JUEGO])
        self.assertEqual(len(d["partidos"]), 1)
        self.assertNotIn("periodos", d["partidos"][0])
        self.assertTrue(any("cuartos" in a for a in d["avisos"]))

    @unittest.skipUnless(shutil.which("node"), "sin Node: no se compara la página con Python")
    def test_la_pagina_da_las_mismas_cuentas(self):
        datos = pe.para_pagina(JUEGO, PAR["prob"], PARP)["linea"]
        codigo = ("const n=require(process.argv[1]),x=JSON.parse(require('fs').readFileSync(0));"
                  "console.log(JSON.stringify(Object.values(x.d).map(P=>x.a.map(([a,l])=>"
                  "P.margen?n.cuentasPeriodo(P,a,l):null))))")
        sale = subprocess.run(["node", "-e", codigo, str(SCRIPT)], input=json.dumps({"d": datos, "a": APUESTAS}),
                              capture_output=True, text=True, encoding="utf-8", check=True)
        todos = pe.todos(3.0, 44.0, "linea", PAR["prob"], PARP)
        for q, filas in zip(datos, json.loads(sale.stdout)):
            if q == "p":
                continue
            marg = pe.marginales(todos[q])
            for (apuesta, linea), fila in zip(APUESTAS, filas):
                for js, py in zip(fila, pe.cuentas(marg, apuesta, linea)):
                    self.assertAlmostEqual(js, py, delta=0.004, msg=(q, apuesta, linea))


if __name__ == "__main__":
    unittest.main()
