import contextlib
import copy
import datetime as dt
import shutil
import tempfile
import unittest
from pathlib import Path

from sports.nfl import ajustes as a, historial as h

CONF = {"olvido": 1.0, "freno": 100, "base": -0.08, "olvido_equipo": 0.95, "partidos_bajas": 3}


def partido(semana, qb_local="bueno", qb_visita="regular", marcador=20):
    return {"game_id": "g%d" % semana, "season": 2016, "week": semana, "gameday": "2016-09-%02d" % semana,
            "home_team": "A", "away_team": "B", "home_score": marcador, "away_score": 17,
            "home_qb_id": qb_local, "away_qb_id": qb_visita}


def liga(semanas=5):
    partidos = [partido(s) for s in range(1, semanas + 1)]
    pases = {}
    for p in partidos:
        pases[(p["game_id"], "A")] = [("bueno", 9.0, 30)]
        pases[(p["game_id"], "B")] = [("regular", 0.0, 30)]
    snaps = {(2016, p["week"], t): {"estrella": (0.9, 0.0), "muro": (0.0, 1.0)} for p in partidos for t in "AB"}
    return partidos, (pases, snaps, {})


class Ajustes(unittest.TestCase):
    def test_cambiar_de_qb_mueve_el_margen(self):
        partidos, info = liga()
        igual = a.variables(partidos, info, CONF)["g5"][0]
        partidos[-1]["home_qb_id"] = "novato"
        peor = a.variables(partidos, info, CONF)["g5"][0]
        self.assertAlmostEqual(igual, 0.0, places=6)
        self.assertLess(peor, igual)

    def test_novato_recibe_el_valor_base(self):
        partidos, info = liga()
        partidos[-1]["home_qb_id"] = "novato"
        # nivel del equipo A = el de "bueno": (36 - 8) / (120 + 100)
        self.assertAlmostEqual(a.variables(partidos, info, CONF)["g5"][0], -0.08 - (36 - 8) / 220)

    def test_bajas_favorecen_al_rival(self):
        partidos, (pases, snaps, _) = liga()
        fuera = {(2016, 5, "A"): {"estrella", "muro"}}
        v = a.variables(partidos, (pases, snaps, fuera), CONF)["g5"]
        self.assertAlmostEqual(v[1], -0.9)
        self.assertAlmostEqual(v[2], -1.0)

    def test_no_usa_datos_del_futuro(self):
        partidos, info = liga()
        antes = a.variables(partidos, info, CONF)
        p2, (pases, snaps, fuera) = copy.deepcopy((partidos, info))
        for s in (3, 4, 5):
            pases[("g%d" % s, "A")] = [("bueno", -500.0, 30)]
            snaps[(2016, s, "A")] = {"estrella": (0.0, 0.0)}
        despues = a.variables(p2, (pases, snaps, fuera), CONF)
        for s in (1, 2, 3):
            self.assertEqual(antes["g%d" % s], despues["g%d" % s])

    def test_minimos_cuadrados(self):
        filas = [(1, 0), (0, 1), (1, 1), (2, 1)]
        b = a.minimos_cuadrados(filas, [3 * x - 2 * y for x, y in filas])
        self.assertAlmostEqual(b[0], 3, places=5)
        self.assertAlmostEqual(b[1], -2, places=5)

    def test_carga_y_si_falla_conserva_lo_anterior(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)

        def bajar(url, ruta):
            ruta.parent.mkdir(parents=True, exist_ok=True)
            anio = url[-8:-4]
            if "snap" in url:
                t = "season,week,team,player,position,offense_pct,defense_pct\n%s,1,LA,Juan Pérez Jr.,WR,0.5,0\n"
            else:
                t = "season,week,team,full_name,position,report_status\n%s,1,LA,Juan Pérez,WR,Out\n"
            ruta.write_text(t % anio, encoding="utf-8")

        ahora = dt.datetime(2016, 9, 20, tzinfo=dt.timezone.utc)
        self.assertEqual(a.cargar(tmp, ahora, lambda *_: None, bajar), 0)

        def sin_red(url, ruta):
            raise OSError("sin red")

        self.assertEqual(a.cargar(tmp, ahora, lambda *_: None, sin_red), 1)
        with contextlib.closing(h.abrir(tmp)) as db:
            _, snaps, fuera = a.datos(db)
        self.assertEqual(len(snaps), 2)
        self.assertEqual(set(snaps[(2016, 1, "LAR")]), fuera[(2016, 1, "LAR")])


if __name__ == "__main__":
    unittest.main()
