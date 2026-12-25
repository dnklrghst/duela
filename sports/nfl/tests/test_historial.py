import csv
import gzip
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from sports.nfl import historial as h
from sports.nfl.tests.test_recolector import AHORA


def texto_csv(cols, filas):
    s = io.StringIO()
    w = csv.DictWriter(s, cols)
    w.writeheader()
    w.writerows([{c: f.get(c, "") for c in cols} for f in filas])
    return s.getvalue()


def partidos(puntos="20"):
    base = lambda a: {"game_id": "%d_01_OAK_STL" % a, "season": str(a), "week": "1", "home_team": "STL",
                      "away_team": "OAK", "home_score": puntos, "away_score": "17", "spread_line": "-2.5", "wind": "NA"}
    return texto_csv(h.PARTIDOS, [base(a) for a in range(2015, 2027)])


class Historial(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bajadas, self.dicho, self.romper = [], [], set()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def bajar(self, url, destino):
        anio = int(url.split("_")[-1].split(".")[0])
        self.bajadas.append(anio)
        if anio in self.romper:
            raise OSError("se cortó")
        filas = [{"game_id": "%d_01_OAK_STL" % anio, "play_id": str(i), "posteam": "STL", "defteam": "OAK",
                  "epa": "0.25", "wp": "NA", "home_score": "20", "away_score": "17"} for i in (1, 2)]
        destino.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(destino, "wt", encoding="utf-8", newline="") as f:
            f.write(texto_csv(h.JUGADAS + ("home_score", "away_score"), filas))

    def correr(self, texto=None):
        return h.cargar(self.tmp, AHORA, self.dicho.append, lambda *a: texto or partidos(), self.bajar)

    def pedir(self, sql):
        db = h.abrir(self.tmp)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def test_carga_une_equipos_y_no_duplica(self):
        self.assertEqual(self.correr(), 0)
        antes = self.pedir("SELECT COUNT(*) FROM jugadas")
        self.bajadas = []
        self.assertEqual(self.correr(), 0)
        self.assertEqual(self.bajadas, [2026])  # solo la temporada en curso se vuelve a bajar
        self.assertEqual(self.pedir("SELECT COUNT(*) FROM jugadas"), antes)
        self.assertEqual(antes, [(24,)])
        self.assertEqual(self.pedir("SELECT DISTINCT home_team,away_team,wind FROM partidos"), [("LAR", "LV", None)])
        self.assertEqual(self.pedir("SELECT DISTINCT posteam,epa,wp FROM jugadas"), [("LAR", 0.25, None)])
        self.assertFalse(list((self.tmp / "datos" / "cache_nfl").glob("pbp_*")))

    def test_reanuda_lo_que_se_corto(self):
        self.romper = {2018}
        self.assertEqual(self.correr(), 1)
        self.romper, self.bajadas = set(), []
        self.assertEqual(self.correr(), 0)
        self.assertEqual(self.bajadas, [2018, 2026])

    def test_avisa_si_el_marcador_no_cuadra(self):
        self.assertEqual(self.correr(partidos("99")), 1)
        self.assertIn("no cuadran", " ".join(self.dicho))

    def test_temporada_en_enero(self):
        self.assertEqual(h.temporada_actual(AHORA.replace(year=2027, month=1)), 2026)


if __name__ == "__main__":
    unittest.main()
