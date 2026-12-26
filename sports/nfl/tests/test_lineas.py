import contextlib
import datetime as dt
import shutil
import tempfile
import unittest
from pathlib import Path

from sports.nfl import ajustes, historial as h, lineas, probabilidades as pr, recolector as r, vivo

PROB = {"margen": {"pesos": {"3": 2.6, "7": 1.7}, "sigma": 12.75, "sigma_duela": 13.0},
        "total": {"pesos": {}, "sigma": 13.5, "sigma_duela": 13.75}}
JUEGO = {"id": "9", "local": "SEA", "visita": "LAR", "inicio": dt.datetime(2026, 12, 27, 18, tzinfo=dt.timezone.utc),
         "margen": 3.0, "total_duela": 45.0, "qb": {}, "notas": [],
         "linea": {"spread_local": -3.0, "total": 44.0, "visto": "2026-12-26T12:00:00+00:00"}}
PAR = {"elo": {"k": 20, "arrastre": 0.55, "casa": 40},
       "modelo": {"olvido": 0.975, "arrastre": 0.35, "penal_of": 300, "mult_def": 4.0, "limite_wp": 0.0},
       "coef": {"b_margen": 70, "a_total": 0, "b_total": 40},
       "bajas": {"conf": {"olvido": 1.0, "freno": 100, "base": -0.08, "olvido_equipo": 0.95, "partidos_bajas": 3},
                 "coef": [20, 1, 1]}}


class Probabilidades(unittest.TestCase):
    def test_suman_uno_y_respetan_los_numeros_clave(self):
        d = pr.distribucion(3.0, 13, {"3": 2.6})
        self.assertAlmostEqual(sum(d.values()), 1.0)
        self.assertGreater(d[3], d[2] * 2)
        self.assertGreater(d[-3], d[-2] * 2)

    def test_empate_solo_en_lineas_enteras(self):
        d = pr.distribucion(2.5, 13, {})
        self.assertGreater(pr.del_lado(d, -3)[2], 0)
        self.assertEqual(pr.del_lado(d, -3.5)[2], 0)
        self.assertEqual(sum(pr.total_lado(pr.distribucion(44, 13, {}, True), 44.5, True)[2:]), 0)

    def test_los_dos_lados_son_complementarios(self):
        d = pr.distribucion(4, 13, {"3": 2.0})
        gana, pierde, empate = pr.del_lado(d, -3)
        otro = pr.del_lado(d, 3, -1)
        self.assertAlmostEqual(gana, otro[1])
        self.assertAlmostEqual(empate, otro[2])
        t = pr.distribucion(44, 13, {}, True)
        self.assertAlmostEqual(pr.total_lado(t, 41, True)[0], pr.total_lado(t, 41, False)[1])
        self.assertGreater(pr.total_lado(t, 30.5, True)[0], 0.8)

    def test_momio_justo_no_gana_ni_pierde(self):
        g, p = 0.444, 0.463
        self.assertAlmostEqual(g * pr.momio_justo(g, p) + (1 - g - p) - 1, 0)


class Veredicto(unittest.TestCase):
    def cuenta(self, linea, duela, momio):
        arma = lambda g: (g, 1 - g, 0.0, g * momio - 1)
        return lineas.veredicto({"linea": arma(linea), "duela": arma(duela)}, momio)

    def test_casos(self):
        self.assertIn("NO conviene", self.cuenta(0.50, 0.50, 1.91))
        self.assertIn("Solo Duela", self.cuenta(0.50, 0.60, 1.91))
        self.assertIn("apenas", self.cuenta(0.50, 0.60, 2.04))
        self.assertIn("DUDOSO", self.cuenta(0.56, 0.50, 1.91))
        self.assertIn("NO comprobada", self.cuenta(0.57, 0.57, 1.91))
        self.assertIn("Posible error", self.cuenta(0.50, 0.50, 5.0))

    def test_sin_linea_no_decide(self):
        c = lineas.cuentas({**JUEGO, "linea": None}, PROB, "local", -3.0, 3.0)
        self.assertIn("no alcanza", lineas.veredicto(c, 3.0))

    def test_menu_completo(self):
        respuestas = iter(["1", "SEA", "-3", "1.91", "mas", "44.25", "1.9", "", ""])
        dicho = []
        lineas.menu([JUEGO], PROB, dt.datetime(2026, 12, 26, 13, tzinfo=dt.timezone.utc),
                    lambda _: next(respuestas), dicho.append)
        texto = "\n".join(dicho)
        for parte in ("se devuelve", "momio justo", "NO conviene", "entera o en .5"):
            self.assertIn(parte, texto)
        self.assertNotIn(" -0 ", texto)


class Vivo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        with contextlib.closing(h.abrir(self.tmp)) as db, db:
            db.executescript(ajustes.ESQUEMA)
            partidos, jugadas = [], []
            for s in range(1, 5):
                jugado = s < 4
                x = {"game_id": "g%d" % s, "season": 2026, "week": s, "gameday": "2026-09-%02d" % (s * 7),
                     "home_team": "SEA", "away_team": "LAR", "home_score": 24 if jugado else None,
                     "away_score": 17 if jugado else None, "location": "Home", "espn": "9" if s == 4 else str(s),
                     "home_qb_id": "q1" if jugado else None, "away_qb_id": "q2" if jugado else None,
                     "home_qb_name": "Sam Bueno" if jugado else None, "away_qb_name": "Luis Malo" if jugado else None}
                partidos.append([x.get(c) for c in h.PARTIDOS])
                for i, (equipo, q, epa) in enumerate((("SEA", "q1", 0.3), ("LAR", "q2", -0.2))):
                    if jugado:
                        j = {"game_id": x["game_id"], "play_id": i, "season": 2026, "posteam": equipo,
                             "play_type": "pass", "epa": epa, "wp": 0.5, "passer_player_id": q}
                        jugadas.append([j.get(c) for c in h.JUGADAS])
            h.insertar(db, "partidos", h.PARTIDOS, partidos)
            h.insertar(db, "jugadas", h.JUGADAS, jugadas)
            db.execute("INSERT INTO snaps VALUES(2026,3,'SEA','estrella','WR',0.9,0)")

    def proyectar(self, qb, bajas=()):
        juego = {**JUEGO, "inicio": dt.datetime(2026, 9, 28, 18, tzinfo=dt.timezone.utc),
                 "qb": qb, "bajas": {"SEA": list(bajas), "LAR": []}}
        with contextlib.closing(h.abrir(self.tmp)) as db:
            return vivo.proyectar(db, [juego], PAR, dt.date(2026, 9, 25))

    def test_quarterback_y_bajas_mueven_el_margen(self):
        titulares = {"local": "Sam Bueno", "visita": "Luis Malo"}
        base = self.proyectar(titulares)[0][0]
        suplente = self.proyectar({"local": "Juan Nuevo", "visita": "Luis Malo"})[0][0]
        sin_estrella = self.proyectar(titulares, [["Estrella", "WR", "Out"]])[0][0]
        duda = self.proyectar(titulares, [["Estrella", "WR", "Questionable"]])[0][0]
        self.assertLess(suplente["margen"], base["margen"])
        self.assertIn("novato", suplente["notas"][0])
        self.assertAlmostEqual(base["margen"] - sin_estrella["margen"], 0.9)
        self.assertEqual(duda["margen"], base["margen"])

    def test_avisa_si_el_titular_esta_fuera(self):
        j = self.proyectar({"local": "Sam Bueno"}, [["Sam Bueno", "QB", "Out"]])[0][0]
        self.assertTrue(any("OJO" in n for n in j["notas"]))

    def test_sin_datos_avisa(self):
        vacio = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, vacio, ignore_errors=True)
        juegos, avisos = vivo.cargar(vacio, dt.datetime(2026, 9, 25, tzinfo=dt.timezone.utc), PAR)
        self.assertEqual(juegos, [])
        self.assertIn("Actualizar.cmd", avisos[0])


if __name__ == "__main__":
    unittest.main()
