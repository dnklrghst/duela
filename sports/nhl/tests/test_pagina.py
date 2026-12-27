import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from core import util
from sports.nhl import examen_mercados as ex, historial, pagina as pg, recolector as r
from sports.nhl.tests.test_mercados import con_periodos

AHORA = datetime(2027, 3, 1, 15, 0, tzinfo=timezone.utc)


def historial_de_prueba(raiz):
    db = historial.abrir(raiz)
    with db:
        for p in con_periodos():
            g, s = p["id"], p["season"]
            db.execute("INSERT INTO partidos VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                       (g, s, "R", p["fecha"], "", p["local"], p["visita"], "final", *p["marcador"], p["final"], ""))
            for n, (l, v) in p["periodos"].items():
                db.execute("INSERT INTO periodos VALUES(?,?,?,?,?,?,?,?)", (g, s, n, "REG", l, v, 10, 9))
            db.execute("INSERT INTO vacias VALUES(?,?,?,?)", (g, s, 0, 0))
            for i, (pid, tiros, atajadas) in enumerate(p["porteros"]):
                equipo, rival = (p["local"], p["visita"]) if i == 0 else (p["visita"], p["local"])
                db.execute("INSERT INTO porteros VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (g, s, p["fecha"], pid, "J. " + equipo.title(), equipo, rival, int(i == 0), 1, 3600,
                            tiros, atajadas, tiros - atajadas, "W"))
        for anio in range(historial.PRIMERA, 2028):
            db.execute("INSERT OR REPLACE INTO cargas VALUES(?,?,?)", (anio, 1, historial.VERSION))
    db.close()


def proximo(raiz, pid="1", local="AAA", visita="BBB", inicio="2027-03-02T00:00Z", estado="Confirmed"):
    db = r.abrir(raiz)
    partido = {"id": pid, "temporada": 2027, "tipo": "R", "inicio": inicio, "local": local, "visita": visita,
               "estado": "pre", "goles_local": None, "goles_visita": None}
    linea = dict.fromkeys(r.CAMPOS)
    linea.update(casa="X", crudo="{}", spread_local=-1.5, precio_spread_local=165, precio_spread_visita=-200,
                 total=5.5, precio_over=-110, precio_under=-110, ml_local=-150, ml_visita=130)
    r.guardar(db, [(partido, linea, {local: ["Juan Aaa", estado]})], AHORA)
    db.close()


class Pagina(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def generar(self, **cambios):
        historial_de_prueba(self.tmp)
        proximo(self.tmp, **cambios)
        return pg.generar(self.tmp, AHORA)

    def test_partido_completo(self):
        datos = self.generar()
        j = datos["partidos"][0]
        self.assertEqual((j["local"], j["porteros"]["local"]["elegido"]), ("AAA", 1))
        self.assertEqual(len(j["combos"]), len(j["porteros"]["local"]["opciones"]))
        self.assertEqual(len(j["combos"][0]), len(j["porteros"]["visita"]["opciones"]))
        self.assertEqual(len(j["combos"][0][0]["p"]), len(datos["activos"]))
        self.assertEqual(len(j["combos"][0][0]["periodos"]), 3)
        self.assertAlmostEqual(j["linea"]["prob"]["ml"], 0.58, 2)
        self.assertEqual(util.leer_json(self.tmp / "docs" / "nhl.json")["partidos"][0]["id"], "1")

    def test_sin_confirmar_se_usa_el_habitual(self):
        lado = self.generar(estado="Probable")["partidos"][0]["porteros"]["local"]
        self.assertEqual(lado["elegido"], 0)
        self.assertFalse(lado["anunciado"]["confirmado"])
        self.assertEqual(lado["anunciado"]["indice"], 1)

    def test_no_publica_casas(self):
        self.assertNotIn('"casa"', json.dumps(self.generar()))

    def test_foto_no_se_repite_ni_se_modifica(self):
        self.generar()
        self.assertEqual(pg.generar(self.tmp, AHORA)["fotografiados"], 1)
        db = sqlite3.connect(str(self.tmp / "datos" / "nhl.sqlite"))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM fotos").fetchone()[0], 1)
        for orden in ("UPDATE fotos SET datos=''", "DELETE FROM fotos"):
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(orden)
        db.close()

    def test_sin_historial_no_toca_la_pagina(self):
        util.guardar_json(self.tmp / "docs" / "nhl.json", {"viejo": 1})
        with mock.patch.object(util, "hablar"):
            self.assertEqual(pg.principal(self.tmp), 1)
        self.assertEqual(util.leer_json(self.tmp / "docs" / "nhl.json"), {"viejo": 1})

    def test_avisa_solo_si_faltan_resultados(self):
        def avisa():
            return any("historial llega" in a for a in pg.generar(self.tmp, AHORA)["avisos"])

        historial_de_prueba(self.tmp)   # su último partido es muy anterior a AHORA
        proximo(self.tmp)
        self.assertFalse(avisa())       # descanso: el calendario no tiene partidos en medio
        db = historial.abrir(self.tmp)
        with db:
            db.execute("INSERT INTO partidos(game_id,season,fecha,local,visita,estado) "
                       "VALUES('p',2027,'2027-02-20','AAA','BBB','pre')")
        db.close()
        self.assertTrue(avisa())

    def test_nombres_de_portero(self):
        self.assertTrue(pg.mismo("J. Swayman", "Jeremy Swayman"))
        self.assertTrue(pg.mismo("U. Luukkonen", "Ukko-Pekka Luukkonen"))
        self.assertFalse(pg.mismo("J. Swayman", "Mark Swayman"))

    def test_lee_el_informe_completo(self):
        tablas = pg.examen(pg.INFORME.read_text(encoding="utf-8"))
        usar = json.loads(ex.PARAMETROS.read_text(encoding="utf-8"))["usar"]
        self.assertEqual((set(tablas["examen"]), set(tablas["nuevos"])), (set(usar), set(usar)))


@unittest.skipUnless(shutil.which("node"), "sin node")
class Javascript(unittest.TestCase):
    def test_cuentas_de_la_pagina(self):
        js = Path(__file__).resolve().parents[3] / "docs" / "nhl.js"
        codigo = """const n=require(process.argv[1]),c={dif_error:.2,margen_momio:.05},l={puck:1.5,total:6,prob:{ml:.6,puck:.7,total:.5}};
console.log(JSON.stringify([n.deLaLinea(l,"puck_visita_-1.5")[0],n.deLaLinea(l,"puck_local_-1.5"),n.deLaLinea(l,"total_5.5"),
n.veredicto(.6,2,null,false,false,c)[0],n.veredicto(.9,2,null,true,false,c)[1].slice(0,7),n.veredicto(.45,2,null,true,false,c)[0],
n.veredicto(.55,2,.45,true,false,c)[0],n.veredicto(.55,2,.55,true,false,c)[0],n.probabilidad({activos:["a"],liga:{b:[.2,.8]}},{p:[.7]},"b")]))"""
        x = json.loads(subprocess.run(["node", "-e", codigo, str(js)], capture_output=True, text=True,
                                      check=True).stdout)
        self.assertAlmostEqual(x[0], 0.3)
        self.assertEqual(x[1:], [None, None, "aviso", "Posible", "mal", "aviso", "ok", {"p": [0.2, 0.8], "activo": False}])


if __name__ == "__main__":
    unittest.main()
