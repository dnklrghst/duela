import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from core.fuentes import ErrorFuente
from sports.nhl import recolector as r

AHORA = datetime(2026, 12, 27, 15, 0, tzinfo=timezone.utc)


def dia(total=6.5, estado="pre", final=False):
    """Armado a mano con las claves que ESPN usa en la NFL; falta confirmar que la NHL llegue igual."""
    def m(linea, momio):
        x = {"close": {"odds": momio}}
        if linea:
            x["close"]["line"] = linea
        return x
    odds = {"provider": {"name": "X"}, "spread": -1.5, "overUnder": total,
            "moneyline": {"home": m(None, "-150"), "away": m(None, "+130")},
            "pointSpread": {"home": m("-1.5", "+165"), "away": m("+1.5", "-200")},
            "total": {"over": m("o%s" % total, "-110"), "under": m("u%s" % total, "-110")}}
    lados = [{"homeAway": "home", "team": {"abbreviation": "TB"}, "score": "3",
              "probables": [{"athlete": {"displayName": "Portero Uno"}, "status": {"name": "Probable"}}]},
             {"homeAway": "away", "team": {"abbreviation": "MTL"}, "score": "2"}]
    return {"events": [{"id": "1", "date": "2026-12-28T00:00Z", "season": {"year": 2027, "type": 2},
                        "status": {"type": {"state": estado, "completed": final}},
                        "competitions": [{"competitors": lados, "odds": [odds]}]}, {"id": "raro"}]}


class Falsa:
    def __init__(self, datos=None, error=None):
        self.datos, self.error = datos, error

    def pedir(self, url, vigencia_s=0, guardar=True):
        if self.error:
            raise self.error
        if url.endswith("injuries"):
            return {"injuries": [{"injuries": [{"status": "Out", "athlete": {
                "displayName": "Lesionado", "team": {"abbreviation": "TB"}}}]}]}, False, ""
        return (self.datos if url.endswith("20261227") else {"events": []}), False, ""


class Recolector(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def correr(self, consulta, ahora=AHORA):
        return r.recolectar(self.tmp, consulta, ahora, lambda m: None)

    def filas(self, sql):
        db = sqlite3.connect(str(self.tmp / "datos" / "nhl.sqlite"))
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def test_guarda_linea_portero_y_lesionados(self):
        self.assertEqual(self.correr(Falsa(dia())), 0)
        self.assertEqual(self.filas("SELECT spread_local,total,ml_local,ml_visita FROM lineas"),
                         [(-1.5, 6.5, -150, 130)])
        self.assertEqual(self.filas("SELECT local FROM partidos"), [("TBL",)])
        self.assertEqual([x[:2] for x in self.filas("SELECT tipo,equipo FROM previas ORDER BY tipo")],
                         [("bajas", "TBL"), ("portero", "TBL")])

    def test_solo_si_cambia_y_nunca_tras_empezar(self):
        self.correr(Falsa(dia()))
        self.correr(Falsa(dia()), AHORA.replace(hour=16))
        self.correr(Falsa(dia(6.0)), AHORA.replace(hour=17))
        self.correr(Falsa(dia(5.5, "in")), datetime(2026, 12, 28, 1, tzinfo=timezone.utc))
        self.assertEqual([x[0] for x in self.filas("SELECT total FROM lineas ORDER BY visto")], [6.5, 6.0])
        db = r.abrir(self.tmp)
        for sql in ("UPDATE lineas SET total=1", "DELETE FROM lineas", "DELETE FROM previas"):
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute(sql)
        db.close()

    def test_fuente_caida_no_revienta(self):
        self.assertEqual(self.correr(Falsa(error=ErrorFuente("bloqueado", 403))), 1)


class NoTocaLoDemas(unittest.TestCase):
    def test_actualizar_cmd_sigue_aunque_nhl_falle(self):
        lineas = (Path(__file__).resolve().parents[3] / "Actualizar.cmd").read_text(encoding="ascii").splitlines()
        nhl = next(i for i, x in enumerate(lineas) if "sports.nhl.recolector" in x)
        nba = next(i for i, x in enumerate(lineas) if "actualizar.py" in x)
        self.assertLess(nhl, nba)
        self.assertFalse(any("exit" in x for x in lineas[nhl:nhl + 3]))


if __name__ == "__main__":
    unittest.main()
