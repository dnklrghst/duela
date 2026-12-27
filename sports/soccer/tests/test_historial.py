"""Datos de prueba inventados para revisar el programa; no son resultados reales."""
import csv
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError

from core.fuentes import ErrorFuente
from sports.soccer import historial as h

AHORA = datetime(2026, 12, 27, tzinfo=timezone.utc)


def texto_csv(columnas, filas):
    s = io.StringIO()
    w = csv.DictWriter(s, columnas, restval="")
    w.writeheader()
    w.writerows(filas)
    return s.getvalue()


COL_OPEN = ["date", "home", "away", "ft_home", "ft_away", "ht_home", "ht_away"] + [
    "%s_%s" % (lado, v[0]) for v in h.ESTADISTICAS.values() for lado in ("home", "away")]
COL_JUG = ["date", "home", "away", "team", "player_id", "name", "position", "starter"] + list(h.JUGADOR.values())
COL_X = ["Division", "MatchDate", "HomeTeam", "AwayTeam", "FTHome", "FTAway", "HTHome", "HTAway", "OddHome",
         "OddDraw", "OddAway", "Over25", "Under25"] + [
    lado + v[1] for v in h.ESTADISTICAS.values() for lado in ("Home", "Away")]


def bajar(url):
    if "football-data" in url:
        raise OSError("bloqueada")
    if url.endswith("Matches.csv"):
        # El mismo partido de open-matchday: un día antes, otro nombre y con el descanso
        return texto_csv(COL_X, [{"Division": "E0", "MatchDate": "2026-08-21", "HomeTeam": "Man United",
                                  "AwayTeam": "Tottenham", "FTHome": "2", "FTAway": "1", "HTHome": "1",
                                  "HTAway": "0", "OddHome": "2.5", "HomeCorners": "99"}])
    if "openfootball" in url:
        if "2026-27/en.1" in url:
            return json.dumps({"matches": [{"date": "2026-08-22", "team1": "Manchester United FC",
                                            "team2": "Tottenham Hotspur FC", "score": {"ft": [3, 1]}}]})
        raise HTTPError(url, 404, "no", None, None)
    if "ENG_1_premier-league/results_2627" in url:
        return texto_csv(COL_OPEN, [{"date": "2026-08-22", "home": "Man Utd", "away": "Spurs", "ft_home": "2",
                                     "ft_away": "1", "home_corners": "6", "away_corners": "4"}])
    if "ENG_1_premier-league/players_2627" in url:
        return texto_csv(COL_JUG, [{"date": "2026-08-22", "home": "Man Utd", "away": "Spurs", "team": "Spurs",
                                    "player_id": "7", "name": "Jugador Uno", "starter": "1", "shots": "3"}])
    return texto_csv(COL_OPEN, [])


class SinEspn:
    def pedir(self, url, vigencia_s=0, guardar=True):
        raise ErrorFuente("bloqueada", 403)


class Historial(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dicho = []

    def correr(self, fuente=bajar):
        return h.cargar(self.tmp, AHORA, self.dicho.append, fuente, SinEspn())

    def filas(self, sql):
        db = h.abrir(self.tmp)
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def test_une_fuentes_y_correr_dos_veces_no_duplica(self):
        self.assertEqual(self.correr(), 0)
        antes = [self.filas("SELECT * FROM %s" % t) for t in ("partidos", "jugadores", "diferencias", "comparados")]
        self.assertEqual(self.correr(), 0)
        self.assertEqual(antes, [self.filas("SELECT * FROM %s" % t)
                                 for t in ("partidos", "jugadores", "diferencias", "comparados")])
        self.assertEqual(self.filas("SELECT fecha,local,visita,goles_local,ht_local,esquinas_local,momio_local "
                                    "FROM partidos"), [("2026-08-22", "Man Utd", "Spurs", 2, 1, 6, 2.5)])
        self.assertEqual(self.filas("SELECT equipo,nombre,tiros,goles FROM jugadores"),
                         [("Spurs", "Jugador Uno", 3, None)])  # lo vacío queda vacío, no en cero

    def test_marcador_distinto_se_anota_y_manda_la_prioridad(self):
        self.correr()
        self.assertEqual(self.filas("SELECT marcador_b FROM diferencias"), [("3-1",)])
        self.assertTrue(any("distintos 1" in m for m in self.dicho))
        self.assertTrue(any("football-data NO respondió" in m for m in self.dicho))

    def test_si_una_fuente_falla_no_se_borra_nada(self):
        self.correr()

        def nada(url):
            raise OSError("sin internet")
        self.assertEqual(self.correr(nada), 1)
        self.assertEqual(self.filas("SELECT COUNT(*) FROM partidos"), [(1,)])
        self.assertEqual(self.filas("SELECT COUNT(*) FROM jugadores"), [(1,)])

    def test_espn_no_duplica_con_un_nombre_desconocido(self):
        def lado(donde, nombre):
            return {"homeAway": donde, "team": {"displayName": nombre}, "score": "1"}

        class Espn:
            def pedir(self, url, vigencia_s=0, guardar=True):
                return {"events": [{"id": "1", "date": "2026-08-02T00:00Z",
                                    "status": {"type": {"state": "post", "completed": True}},
                                    "competitions": [{"competitors": [lado("home", "Club America"),
                                                                      lado("away", "Equipo Raro")]}]}]}, False, ""
        db, raros = h.abrir(self.tmp), set()
        self.addCleanup(db.close)
        h.huecos_espn(db, "MX", Espn(), AHORA, raros, self.dicho.append, h.date(2026, 8, 1))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM partidos").fetchone(), (0,))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM cargas").fetchone(), (0,))
        self.assertEqual(raros, {("MX", "Equipo Raro")})

    def test_corrige_fechas_volteadas_solo_si_se_nota(self):
        def leer(division, fechas):
            texto = texto_csv(COL_X, [{"Division": division, "MatchDate": f, "HomeTeam": "A", "AwayTeam": "B",
                                       "FTHome": "1", "FTAway": "0"} for f in fechas])
            return [p["fecha"] for v in h.leer_xgabora(texto, set()).values() for p in v]
        # sábados 1 sep, 6 oct y 3 nov de 2012, escritos al revés; el 22 sep viene bien
        self.assertEqual(leer("MEX", ["2012-01-09", "2012-06-10", "2012-03-11", "2012-09-22"]),
                         ["2012-09-01", "2012-10-06", "2012-11-03", "2012-09-22"])
        bien = ["2012-09-01", "2012-10-06", "2012-11-03"]
        self.assertEqual(leer("MEX", bien), bien)
        self.assertEqual(leer("E0", ["2012-01-09"]), ["2012-01-09"])

    def test_la_base_vieja_se_aparta_sin_borrarse(self):
        (self.tmp / "datos").mkdir()
        vieja = sqlite3.connect(str(self.tmp / "datos" / "soccer_historial.sqlite"))
        vieja.execute("CREATE TABLE marca(x)")
        vieja.commit()
        vieja.close()
        for _ in range(2):
            h.abrir(self.tmp).close()
        self.assertTrue((self.tmp / "datos" / "soccer_historial_viejo.sqlite").exists())
        self.assertEqual(self.filas("SELECT name FROM sqlite_master WHERE name='marca'"), [])

    def test_tiempo_extra_no_cuenta(self):
        db = h.abrir(self.tmp)
        self.addCleanup(db.close)
        base = dict({c: None for c in h.DATOS}, liga="ARG", fecha="2026-05-13", local="Rosario Central",
                    visita="Racing Club")
        for _ in range(2):
            h.guardar(db, [dict(base, goles_local=2, goles_visita=1, esquinas_local=3)], "open-matchday")
            h.guardar(db, [dict(base, goles_local=1, goles_visita=1)], "football-data")
        self.assertEqual(db.execute("SELECT goles_local, goles_visita, esquinas_local FROM partidos").fetchall(),
                         [(1, 1, None)])

    def test_temporadas(self):
        self.assertEqual(h.temporada("ENG1", "2020-08-01"), 2019)
        self.assertEqual(h.temporada("MX", "2026-07-17"), 2026)
        self.assertEqual(h.temporada("ARG", "2026-02-01"), 2026)


if __name__ == "__main__":
    unittest.main()
