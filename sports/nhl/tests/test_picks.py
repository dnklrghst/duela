import json
import shutil
import sqlite3
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path

from sports.nhl import picks
from sports.nhl.tests.test_jugadores import temporada

JUEGO = {"id": "1", "local": "AAA", "visita": "BBB"}


def lados(confirmado=True):
    def lado(pid):
        return {"opciones": [{"id": None}, {"id": pid, "nombre": "G. " + pid, "baja": False}],
                "anunciado": {"confirmado": confirmado, "indice": 1}}
    return {"local": lado("gAAA"), "visita": lado("gBBB")}


class Picks(unittest.TestCase):
    def setUp(self):
        self.jug = picks.preparar(temporada())

    def armar(self, bajas=None, confirmado=True):
        return picks.de_partido(*self.jug, JUEGO, lados(confirmado), bajas or {}, picks.AJUSTES)

    def test_candidatos_en_rango_calibrado_y_maximo_dos(self):
        d = self.armar()
        buenas = picks.calibradas(self.jug[2])
        self.assertTrue(d["candidatos"])
        for c in d["candidatos"]:
            self.assertTrue(0.70 <= c["p"] <= 0.92)
            self.assertIn(picks.pj.banda(c["p"]), buenas["%s %s" % (c["stat"], c["linea"])])
        for pid in {c["id"] for c in d["candidatos"]}:
            self.assertLessEqual(sum(c["id"] == pid for c in d["candidatos"]), 2)

    def test_quita_bajas_y_no_propone_dudosos(self):
        d = self.armar({"AAA": [["Juan AAA", "C", "Out"]]})
        self.assertNotIn("a1", [x["id"] for x in d["lista"]])
        self.assertEqual(d["fuera"], [["AAA", "Juan AAA", "Out"]])
        d = self.armar({"AAA": [["Juan AAA", "C", "Day-To-Day"]]})
        self.assertTrue(next(x for x in d["lista"] if x["id"] == "a1")["duda"])
        self.assertNotIn("a1", [c["id"] for c in d["candidatos"] + d["diferencias"]])

    def test_portero_sin_confirmar_no_es_candidato(self):
        d = self.armar(confirmado=False)
        self.assertNotIn("atajadas", [c["stat"] for c in d["candidatos"]])
        self.assertEqual(set(d["porteros"]), {"gAAA", "gBBB"})

    def test_foto_fija(self):
        db = sqlite3.connect(":memory:")
        db.executescript(picks.ESQUEMA)
        d = self.armar()
        for hora in (1, 2):
            picks.foto(db, "1", d, datetime(2027, 1, 1, hora, tzinfo=timezone.utc))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM fotos_jugadores").fetchone()[0], 1)
        for orden in ("UPDATE fotos_jugadores SET datos=''", "DELETE FROM fotos_jugadores"):
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(orden)
        db.close()


@unittest.skipUnless(shutil.which("node"), "sin node")
class Javascript(unittest.TestCase):
    def test_mi_linea(self):
        js = Path(__file__).resolve().parents[3] / "docs" / "nhl.js"
        codigo = """const n=require(process.argv[1]),c={dif_error:.2,margen_momio:.05},e=[.8,.55,.3];
const a=n.deJugador(e,1.5,"mas"),b=n.deJugador(e,2,"menos"),z=n.deJugador(e,9.5,"mas");
console.log(JSON.stringify([a.p,b.p,b.empate,z.p,n.juicioJugador(a,2.2,null,c)[1].slice(0,4),
n.juicioJugador(a,2.2,["50"],c)[0],n.juicioJugador(a,1.5,["50"],c)[0],n.juicioJugador(a,2.2,["70"],c)[0]]))"""
        x = json.loads(subprocess.run(["node", "-e", codigo, str(js)], capture_output=True, text=True,
                                      check=True).stdout)
        for real, esperado in zip(x[:4], (0.55, 0.45, 0.25, 0.0)):
            self.assertAlmostEqual(real, esperado)
        self.assertEqual(x[4:], ["SIN ", "ok", "mal", "aviso"])


if __name__ == "__main__":
    unittest.main()
