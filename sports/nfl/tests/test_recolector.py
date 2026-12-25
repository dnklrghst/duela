import csv
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from core.fuentes import ErrorFuente
from sports.nfl import recolector as r

AHORA = datetime(2026, 12, 25, 7, 0, tzinfo=timezone.utc)


def momento(linea, momio, abre=None):
    x = {"close": {"odds": momio}}
    if linea:
        x["close"]["line"] = linea
        x["open"] = {"line": abre or linea, "odds": "-110"}
    return x


def dia_espn(linea="-3.5", estado="pre", final=False):
    """Armado a mano con las claves que mostró ESPN el 24-dic-2026 (no es una captura completa)."""
    odds = {"provider": {"name": "DraftKings"}, "details": "CHI " + linea, "spread": float(linea), "overUnder": 48.5,
            "moneyline": {"home": momento(None, "-172"), "away": momento(None, "EVEN")},
            "pointSpread": {"home": momento(linea, "-101", "-2.5"), "away": momento("+3.5", "-119")},
            "total": {"over": momento("o48.5", "-104", "o46.5"), "under": momento("u48.5", "-116")}}
    lados = [{"homeAway": "home", "team": {"abbreviation": "CHI"}, "score": "20"},
             {"homeAway": "away", "team": {"abbreviation": "GB"}, "score": "17"}]
    return {"events": [{"id": "401873141", "date": "2026-12-25T18:00Z", "season": {"year": 2026, "type": 2},
                        "week": {"number": 16}, "status": {"type": {"state": estado, "completed": final}},
                        "competitions": [{"competitors": lados, "odds": [odds]}]},
                       {"id": "raro"}]}


def csv_nflverse():
    f = {"game_id": "2026_16_GB_CHI", "season": "2026", "game_type": "REG", "week": "16", "gameday": "2026-12-25",
         "gametime": "13:00", "away_team": "GB", "home_team": "LA", "away_score": "", "home_score": "",
         "espn": "401873141", "spread_line": "3", "total_line": "47.5", "home_moneyline": "-167",
         "away_moneyline": "141", "home_spread_odds": "-116", "away_spread_odds": "-104",
         "over_odds": "-114", "under_odds": "-105"}
    s = io.StringIO()
    w = csv.DictWriter(s, list(f))
    w.writeheader()
    w.writerow(f)
    return s.getvalue()


class Falsa:
    def __init__(self, datos=None, error=None):
        self.datos, self.error = datos, error

    def pedir(self, url, vigencia_s=0, guardar=True):
        if self.error:
            raise self.error
        return (self.datos if url.endswith("20261225") else {"events": []}), False, ""


def sin_csv(*a):
    raise OSError("sin red")


class Recolector(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.dicho = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def correr(self, consulta, bajar=sin_csv, ahora=AHORA):
        return r.recolectar(self.tmp, consulta, ahora, bajar, self.dicho.append)

    def filas(self, sql):
        db = sqlite3.connect(str(self.tmp / "datos" / "nfl.sqlite"))
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def test_lee_y_guarda_la_linea_de_espn(self):
        self.correr(Falsa(dia_espn()))
        self.assertEqual(self.filas("SELECT spread_local,precio_spread_local,total,ml_local,ml_visita,"
                                    "apertura_spread,apertura_total,casa FROM lineas"),
                         [(-3.5, -101, 48.5, -172, 100, -2.5, 46.5, "DraftKings")])

    def test_solo_guarda_si_cambia(self):
        self.correr(Falsa(dia_espn()))
        self.correr(Falsa(dia_espn()), ahora=AHORA.replace(hour=8))
        self.correr(Falsa(dia_espn("-4")), ahora=AHORA.replace(hour=9))
        self.assertEqual([x[0] for x in self.filas("SELECT spread_local FROM lineas ORDER BY visto")], [-3.5, -4.0])
        self.assertEqual(self.filas("SELECT visto_antes FROM partidos"), [("2026-12-25T09:00:00+00:00",)])

    def test_no_guarda_lo_que_ya_empezo(self):
        self.correr(Falsa(dia_espn()), ahora=AHORA.replace(hour=18, minute=5))
        self.correr(Falsa(dia_espn(estado="in")))
        self.assertEqual(self.filas("SELECT * FROM lineas"), [])

    def test_no_se_puede_modificar_ni_borrar(self):
        self.correr(Falsa(dia_espn()))
        db = r.abrir(self.tmp)
        for sql in ("UPDATE lineas SET total=1", "DELETE FROM lineas"):
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute(sql)
        db.close()

    def test_guarda_el_resultado_sin_perder_la_linea(self):
        self.correr(Falsa(dia_espn()))
        self.correr(Falsa(dia_espn(estado="post", final=True)), ahora=AHORA.replace(hour=23))
        self.assertEqual(self.filas("SELECT estado,pts_local,pts_visita FROM partidos"), [("final", 20, 17)])
        self.assertEqual(len(self.filas("SELECT * FROM lineas")), 1)

    def test_respaldo_si_espn_falla(self):
        cod = self.correr(Falsa(error=ErrorFuente("bloqueado", 403)), lambda *a: csv_nflverse())
        self.assertEqual(cod, 2)
        self.assertEqual(self.filas("SELECT fuente,spread_local,total FROM lineas"), [("nflverse", -3.0, 47.5)])
        self.assertEqual(self.filas("SELECT inicio,local FROM partidos"), [("2026-12-25T18:00Z", "LAR")])

    def test_si_todo_falla_no_revienta(self):
        self.assertEqual(self.correr(Falsa(error=ErrorFuente("sin internet"))), 1)

    def test_un_dia_ilegible_no_detiene_lo_demas(self):
        self.assertEqual(self.correr(Falsa(datos="basura"), lambda *a: csv_nflverse()), 2)
        self.assertEqual(len(self.filas("SELECT * FROM lineas")), 1)

    def test_datos_raros_no_inventan(self):
        self.assertIsNone(r.numero("OFF"))
        self.assertIsNone(r.momio(""))
        self.assertEqual(r.numero("PK"), 0.0)

    def test_horario_de_verano(self):
        self.assertEqual(r.horario_este(datetime(2026, 9, 13, 13)), -4)
        self.assertEqual(r.horario_este(datetime(2026, 12, 25, 13)), -5)


class NoTocaLaNBA(unittest.TestCase):
    def test_actualizar_cmd_sigue_corriendo_la_nba_aunque_nfl_falle(self):
        lineas = (Path(__file__).resolve().parents[3] / "Actualizar.cmd").read_text(encoding="ascii").splitlines()
        nfl = next(i for i, x in enumerate(lineas) if "sports.nfl.recolector" in x)
        nba = next(i for i, x in enumerate(lineas) if "actualizar.py" in x)
        self.assertLess(nfl, nba)
        self.assertNotIn("exit", lineas[nfl + 1])
        self.assertEqual(lineas[nba + 1], 'set "COD=%errorlevel%"')


if __name__ == "__main__":
    unittest.main()
