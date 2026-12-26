import gzip
import shutil
import tempfile
import unittest
from pathlib import Path

from sports.nfl import historial as h
from sports.nfl import jugadores as j
from sports.nfl.tests.test_historial import partidos, texto_csv
from sports.nfl.tests.test_recolector import AHORA


class Jugadores(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bajadas, self.dicho, self.equipo, self.romper = [], [], "STL", False
        db = h.abrir(self.tmp)
        h.cargar_partidos(db, partidos())
        db.close()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def bajar(self, url, destino):
        anio = int(url.split("_")[-1].split(".")[0])
        self.bajadas.append(anio)
        if self.romper:
            raise OSError("se cortó")
        base = {"game_id": "%d_01_OAK_STL" % anio, "season": str(anio), "team": self.equipo, "opponent_team": "OAK"}
        filas = [dict(base, player_id="a", position_group="WR", targets="5", receiving_yards="40", carries="NA"),
                 dict(base, player_id="b", position_group="DB")]  # defensivo sin ofensiva: no se guarda
        destino.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(destino, "wt", encoding="utf-8", newline="") as f:
            f.write(texto_csv(j.COLUMNAS, filas))

    def correr(self):
        return j.cargar(self.tmp, AHORA, self.dicho.append, self.bajar)

    def pedir(self, sql):
        db = h.abrir(self.tmp)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def test_carga_una_vez_y_une_equipos(self):
        self.assertEqual(self.correr(), 0)
        self.bajadas = []
        self.assertEqual(self.correr(), 0)
        self.assertEqual(self.bajadas, [2026])
        self.assertEqual(self.pedir("SELECT COUNT(*) FROM jugadores"), [(11,)])
        self.assertEqual(self.pedir("SELECT DISTINCT player_id,team,opponent_team,receiving_yards,carries "
                                    "FROM jugadores"), [("a", "LAR", "LV", 40.0, 0.0)])

    def test_un_fallo_no_borra_lo_cargado(self):
        self.correr()
        self.romper = True
        self.assertEqual(self.correr(), 1)
        self.assertEqual(self.pedir("SELECT COUNT(*) FROM jugadores"), [(11,)])

    def test_avisa_si_el_equipo_no_es_del_partido(self):
        self.equipo = "DAL"
        self.assertEqual(self.correr(), 1)
        self.assertIn("no cuadran", " ".join(self.dicho))


if __name__ == "__main__":
    unittest.main()
