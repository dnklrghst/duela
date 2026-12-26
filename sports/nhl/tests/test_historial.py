import csv
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from sports.nhl import historial as h

AHORA = datetime(2026, 12, 26, tzinfo=timezone.utc)


def partido(g, local, visita, pl, pv, estado="OFF"):
    return {"game_id": g, "game_type": "R", "game_date": "2026-10-07", "game_time": "2026-10-07T23:00:00Z",
            "home_team_abbr": local, "away_team_abbr": visita, "home_score": pl, "away_score": pv,
            "game_state": estado, "venue": "X"}


def gol(g, periodo, local, tipo="REG", marca="none"):
    return {"game_id": g, "period_number": periodo, "period_type": tipo, "isHome": "true" if local else "false",
            "goalModifier": marca}


def datos():
    calendario = [partido("1", "BOS", "ARI", 2, 1), partido("2", "BOS", "ATL", 3, 2), partido("3", "BOS", "NYR", 9, 0),
                  partido("4", "NYR", "BOS", 0, 0, "FUT")]
    goles = [gol("1", 1, True), gol("1", 2, False), gol("1", 4, True, "OT"),
             gol("2", 1, True), gol("2", 1, True), gol("2", 2, False), gol("2", 3, False), gol("2", 5, True, "SO"),
             gol("3", 1, True)]
    tiros = [{"game_id": g, "period": p, "period_type": "REG", "home": 10, "away": 8}
             for g in "123" for p in (1, 2, 3)]
    patinador = dict.fromkeys(h.PATINADOR, "1")
    patinador.update(game_id="1", player_id="9", player_name="A. B", team_abbrev="ARI", home_away="away",
                     position="C", toi="16:05", game_date="2026-10-07")
    portero = {"game_id": "1", "player_id": "7", "player_name": "G", "team_abbrev": "BOS", "home_away": "home",
               "toi": "60:00", "starter": "true", "shots_against": "30", "saves": "29", "goals_against": "1",
               "decision": "W"}
    return {"calendario": calendario, "goles": goles, "tiros": tiros, "patinadores": [patinador],
            "porteros": [portero]}


class Historial(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = h.abrir(self.tmp)
        self.addCleanup(self.db.close)

    def escribir(self, x):
        rutas = {}
        for k, filas in x.items():
            rutas[k] = self.tmp / (k + ".csv")
            with rutas[k].open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, list(filas[0]))
                w.writeheader()
                w.writerows(filas)
        return rutas

    def test_periodos_prorroga_y_penales(self):
        self.assertEqual(h.cargar_temporada(self.db, 2027, self.escribir(datos())), (3, 0, 1))
        finales = dict(self.db.execute("SELECT game_id,final FROM partidos"))
        self.assertEqual(finales, {"1": "OT", "2": "SO", "3": None, "4": None})
        # los penales no son periodo y el partido que no cuadra no guarda periodos
        self.assertEqual(self.db.execute("SELECT periodo,goles_local,goles_visita,tiros_local FROM periodos "
                                         "WHERE game_id='2' ORDER BY periodo").fetchall(),
                         [(1, 2, 0, 10), (2, 0, 1, 10), (3, 0, 1, 10)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM periodos WHERE game_id='3'").fetchone()[0], 0)

    def test_jugadores_equipos_y_dos_veces_no_duplica(self):
        rutas = self.escribir(datos())
        h.cargar_temporada(self.db, 2027, rutas)
        h.cargar_temporada(self.db, 2027, rutas)
        self.assertEqual(self.db.execute("SELECT equipo,rival,segundos,hits FROM patinadores").fetchall(),
                         [("UTA", "BOS", 965, 1)])
        self.assertEqual(self.db.execute("SELECT visita FROM partidos WHERE game_id='2'").fetchone()[0], "WPG")
        self.assertEqual(self.db.execute("SELECT titular,atajadas FROM porteros").fetchall(), [(1, 29)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM partidos").fetchone()[0], 4)

    def test_formato_cambiado_no_borra_lo_que_habia(self):
        h.cargar_temporada(self.db, 2027, self.escribir(datos()))
        malo = datos()
        malo["goles"] = [{"otra": 1}]
        with self.assertRaises(ValueError):
            h.cargar_temporada(self.db, 2027, self.escribir(malo))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM partidos").fetchone()[0], 4)

    def test_temporadas_pasadas_no_se_vuelven_a_bajar(self):
        fuente = self.escribir(datos())
        pedidos = []

        def bajar(url, destino):
            pedidos.append(url)
            nombre = url.rsplit("/", 1)[1].rsplit("_", 1)[0]
            k = next(k for k, v in h.ARCHIVOS.items() if v[1] == nombre)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(fuente[k], destino)

        for _ in range(2):
            self.assertEqual(h.cargar(self.tmp, AHORA, lambda m: None, bajar, primera=2026), 0)
        self.assertEqual(sum("_2026.csv" in u for u in pedidos), 5)
        self.assertEqual(sum("_2027.csv" in u for u in pedidos), 10)
        self.assertEqual(h.temporada_actual(datetime(2026, 9, 1)), 2027)

    def test_porteria_vacia_solo_en_los_tres_periodos(self):
        x = datos()
        x["goles"][1] = gol("1", 2, False, marca="empty-net")
        x["goles"][2] = gol("1", 4, True, "OT", "empty-net")
        h.cargar_temporada(self.db, 2027, self.escribir(x))
        self.assertEqual(self.db.execute("SELECT local,visita FROM vacias WHERE game_id='1'").fetchone(), (0, 1))

    def test_base_de_la_version_anterior_se_vuelve_a_bajar(self):
        with self.db:
            self.db.execute("INSERT INTO cargas VALUES(2026,3,1)")
        pedidos = []

        def bajar(url, destino):
            pedidos.append(url)
            raise OSError("sin red")

        h.cargar(self.tmp, AHORA, lambda m: None, bajar, primera=2026)
        self.assertTrue(any("_2026.csv" in u for u in pedidos))

    def test_sin_red_no_revienta(self):
        def bajar(url, destino):
            raise OSError("sin red")
        self.assertEqual(h.cargar(self.tmp, AHORA, lambda m: None, bajar, primera=2027), 1)


if __name__ == "__main__":
    unittest.main()
