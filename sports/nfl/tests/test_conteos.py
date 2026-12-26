import csv
import gzip
import tempfile
import unittest
from pathlib import Path

from sports.nfl import conteos, historial


def fila(juego, equipo, **mas):
    x = {c: "0" for c in conteos.COLUMNAS}
    x.update(game_id=juego, team=equipo, receiving_tds="9", **{k: str(v) for k, v in mas.items()})
    return x


class Conteos(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(self.carpeta.cleanup)
        self.db = historial.abrir(self.carpeta.name)
        self.addCleanup(self.db.close)
        self.db.executescript(conteos.ESQUEMA)

    def cargar(self, filas):
        ruta = Path(self.carpeta.name) / "x.csv.gz"
        with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(filas[0]))
            w.writeheader()
            w.writerows(filas)
        return conteos.cargar_temporada(self.db, 2025, ruta)

    def test_suma_y_capturas_del_rival(self):
        self.db.execute("INSERT INTO partidos(game_id,season,gameday,home_team,away_team) "
                        "VALUES('g',2025,'2025-09-07','LAR','SF')")
        filas = [fila("g", "LA", passing_tds=2, rushing_tds=1, def_tds=1, fg_made=3, passing_interceptions=1,
                      fumbles_lost_total=2, sacks_suffered=1),
                 fila("g", "SF", sacks_suffered=4)]
        self.cargar(filas)
        self.cargar(filas)  # dos veces no duplica
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM conteos").fetchone()[0], 2)
        x = conteos.jugados(self.db)[0][4]
        self.assertEqual(x["td"], (4, 0))           # recepción no se cuenta doble
        self.assertEqual(x["fg"], (3, 0))
        self.assertEqual(x["perdidas"], (3, 0))
        self.assertEqual(x["capturas"], (4, 1))     # las que sufrió el otro

    def test_formato_distinto_no_borra(self):
        self.cargar([fila("g", "SF", fg_made=1)])
        with self.assertRaises(ValueError):
            self.cargar([{"game_id": "g", "team": "SF"}])
        self.assertEqual(self.db.execute("SELECT fg FROM conteos").fetchone()[0], 1)

    def test_reparto_suma_uno_y_respeta_el_promedio(self):
        for dispersion in (0.8, 1.0, 1.3):
            r = conteos.reparto(4.6, dispersion)
            self.assertAlmostEqual(sum(r), 1)
            self.assertAlmostEqual(sum(k * p for k, p in enumerate(r)), 4.6, delta=0.05)
        self.assertEqual(conteos.linea_de(4.6), 4.5)

    def test_cada_lado_usa_sus_puntos(self):
        self.assertEqual(conteos.variables(7, 45, 0, (0, 0))[1:3], [26, 7])
        self.assertEqual(conteos.variables(7, 45, 1, (0, 0))[1:3], [19, -7])


if __name__ == "__main__":
    unittest.main()
