import datetime as dt
import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from sports.nfl import picks
from sports.nfl import probabilidad_jugadores as pj
from sports.nfl import proyecciones as pr
from sports.nfl.tests.test_proyecciones import liga

DIST = picks.leer("distribuciones_jugadores.json")
JS = Path(__file__).resolve().parents[3] / "docs" / "nfl.js"
AHORA = dt.datetime(2026, 12, 26, tzinfo=dt.timezone.utc)


def contexto():
    partidos, filas, equipos = liga(10)
    ctx = picks.Contexto.__new__(picks.Contexto)
    ctx.par, ctx.dist = picks.leer("parametros_jugadores.json"), DIST
    ctx.estado = pr.recorrer(partidos, filas, equipos, pr.CFG)[0]
    ctx.nombres, ctx.grupo, ctx.equipo_de, ctx.equipo = {}, {}, {}, {"A": [], "B": []}
    for (_, e), lista in filas.items():
        ctx.equipo[e].append(lista)
        for x in lista:
            ctx.nombres[x["player_id"]], ctx.grupo[x["player_id"]] = "Nombre " + x["player_id"], x["position_group"]
            ctx.equipo_de[x["player_id"]] = e
    ctx.por_nombre = {picks.ajustes.nombre(n): i for i, n in ctx.nombres.items()}
    return ctx


JUEGO = {"id": "1", "local": "A", "visita": "B", "margen": 3.0, "total_duela": 44.0,
         "inicio": AHORA + dt.timedelta(days=1), "qb": {"local": "Nombre qa", "visita": "Nombre qb"},
         "bajas": {"A": [["Nombre wr1A", "WR", "Out"]], "B": [["Nombre wr1B", "WR", "Questionable"]]}}


class Picks(unittest.TestCase):
    def test_no_salen_los_lesionados_y_la_duda_se_marca(self):
        x = picks.de_partido(contexto(), JUEGO, {})
        nombres = {j["jugador"]: j for j in x["jugadores"]}
        self.assertNotIn("Nombre wr1A", nombres)
        self.assertTrue(nombres["Nombre wr1B"]["duda"])
        self.assertIn("yardas_pase", nombres["Nombre qa"]["m"])
        self.assertTrue(x["anotadores"])
        for c in x["lista"]:
            self.assertGreaterEqual(c["p"], picks.DIFIERE)
            self.assertGreaterEqual(c["momio_min"], round(1.05 / c["p"], 2) - 0.01)

    def test_la_plantilla_deja_fuera_a_quien_casi_no_ha_jugado(self):
        ctx = contexto()
        ctx.equipo["A"][-3].append({"player_id": "viejo"})   # solo 1 de los últimos 4
        ctx.equipo["A"][-1].append({"player_id": "nuevo"})   # jugó el último
        ctx.equipo_de.update(viejo="A", nuevo="A")
        ids = {x["player_id"] for x in ctx.plantilla("A", "qa", set())}
        self.assertIn("nuevo", ids)
        self.assertNotIn("viejo", ids)

    def test_las_fotos_solo_antes_de_empezar_y_no_se_borran(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        x = picks.de_partido(contexto(), JUEGO, {})
        picks.guardar_fotos(tmp, [JUEGO], {"1": x}, AHORA)
        picks.guardar_fotos(tmp, [JUEGO], {"1": x}, AHORA + dt.timedelta(hours=1))  # igual: no repite
        picks.guardar_fotos(tmp, [JUEGO], {"1": x}, AHORA + dt.timedelta(days=2))   # ya empezó
        db = sqlite3.connect(str(tmp / "datos" / "nfl.sqlite"))
        try:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM picks_fotos").fetchone(), (1,))
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("DELETE FROM picks_fotos")
        finally:
            db.close()

    @unittest.skipUnless(shutil.which("node"), "sin Node")
    def test_la_pagina_calcula_igual(self):
        casos = [(m, mu, li) for m, mu in (("yardas_pase", 231.4), ("yardas_recepcion", 48.2), ("recepciones", 4.3),
                                           ("acarreos", 14.0), ("td_pase", 1.4))
                 for li in (0.5, 3.5, 4, 49.5, 224.5)]
        codigo = ("const n=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0));"
                  "console.log(JSON.stringify(d.casos.map(c=>n.masEmpate(d.dist,...c))))")
        salida = json.loads(subprocess.run(["node", "-e", codigo, str(JS)], capture_output=True, text=True,
                                           input=json.dumps({"dist": DIST, "casos": casos}), check=True).stdout)
        for caso, (mas, empate) in zip(casos, salida):
            a, b = pj.mas_y_empate(DIST, *caso)
            self.assertAlmostEqual(mas, a, delta=0.006, msg=caso)
            self.assertAlmostEqual(empate, b, delta=0.006, msg=caso)


if __name__ == "__main__":
    unittest.main()
