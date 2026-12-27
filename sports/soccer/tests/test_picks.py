import json
import shutil
import sqlite3
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path

from sports.soccer import picks

JS = Path(__file__).resolve().parents[3] / "docs" / "soccer.js"
CONF = picks.AJUSTES


def partido(**mas):
    esq = [0.0] * 5 + [0.2] + [0.8]   # casi siempre 6
    return dict({"nuevos": [], "de": {q: esq for q in ("total", "local", "visita")},
                 "dg": {q: [0.5, 0.5] for q in ("total", "local", "visita")}}, **mas)


def jugador(**mas):
    return dict({"id": "1", "n": "Uno", "t": None, "m": 80, "duda": False,
                 "p": {"goles 0.5": 0.3, "tiros 0.5": 0.8, "tiros 1.5": 0.55}}, **mas)


class Candidatos(unittest.TestCase):
    def test_solo_mercados_activos_y_esquinas_primero(self):
        lista, motivos = picks.de_equipos(partido(), {"esq": ["total 4.5"], "goles": [], "aviso": None}, {}, CONF)
        self.assertEqual(motivos, [])
        self.assertEqual(lista, [])   # 100% queda arriba del máximo
        dist = {q: [0.1, 0.1, 0.8] for q in ("total", "local", "visita")}
        lista, _ = picks.de_equipos(partido(de=dist, dg=dist),
                                    {"esq": ["total 1.5"], "goles": ["total 1.5"], "aviso": None}, {}, CONF)
        self.assertEqual([(c["que"], c["p"], c["desde"]) for c in lista], [("esq", 0.8, 1.31), ("goles", 0.8, 1.31)])

    def test_bloqueos(self):
        lista, motivos = picks.de_equipos(partido(), {"esq": ["total 5.5"], "goles": [], "aviso": "mal"}, {}, CONF)
        self.assertEqual((lista, len(motivos)), ([], 1))
        lista, motivos = picks.de_equipos(partido(nuevos=["X"]), {"esq": ["total 5.5"], "goles": []}, {}, CONF)
        self.assertEqual((lista, len(motivos)), ([], 1))

    def test_jugadores_dudosos_banca_y_pocos_minutos_fuera(self):
        jug = {"local": {"j": [jugador(), jugador(id="2", n="Dos", duda=True), jugador(id="3", n="Tres", t=False),
                               jugador(id="4", n="Cuatro", m=20)]}, "visita": {"j": []}}
        cand, anotan = picks.de_jugadores(jug, CONF)
        self.assertEqual([(c["n"], c["stat"], c["linea"]) for c in cand], [("Uno", "tiros", 0.5)])
        self.assertEqual([c["n"] for c in anotan], ["Uno"])

    def test_la_foto_no_se_cambia(self):
        db = sqlite3.connect(":memory:")
        db.executescript(picks.ESQUEMA)
        ahora = datetime(2026, 12, 27, tzinfo=timezone.utc)
        picks.foto(db, "p", {"a": 1}, ahora)
        picks.foto(db, "p", {"a": 1}, ahora.replace(hour=1))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM fotos_candidatos").fetchone()[0], 1)
        for sql in ("UPDATE fotos_candidatos SET datos=''", "DELETE FROM fotos_candidatos"):
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute(sql)
        db.close()

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_revisar_linea_de_jugador(self):
        codigo = ("const m=require(process.argv[1]),a=['tiros 0.5','tiros 1.5'],f=(l,d)=>m.deJugador({'tiros 0.5':.8},"
                  "a,'tiros',l,d);console.log(JSON.stringify([f(.5,'menos'),f(1.5,'mas'),f(6.5,'mas'),f(1,'mas')]))")
        x = json.loads(subprocess.run(["node", "-e", codigo, str(JS)], capture_output=True, text=True,
                                      check=True).stdout)
        self.assertAlmostEqual(x[0]["p"], 0.2)
        self.assertEqual([y["estado"] for y in x[1:]], ["sin calibrar", "apagado", "sin calibrar"])


if __name__ == "__main__":
    unittest.main()
