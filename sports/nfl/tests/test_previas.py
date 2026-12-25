import json
import shutil
import sqlite3
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from core.fuentes import ErrorFuente
from sports.nfl import previas, ver
from sports.nfl import recolector as r
from sports.nfl.tests.test_recolector import AHORA, dia_espn

INICIO = r.fecha("2026-12-25T18:00Z")


def lesionados(estado="Out"):
    jugador = lambda n, pos, e: {"status": e, "athlete": {"displayName": n, "position": {"abbreviation": pos},
                                                          "team": {"abbreviation": "CHI"}}}
    return {"injuries": [{"displayName": "Chicago Bears", "injuries": [
        jugador("Fulano", "QB", estado), jugador("Mengano", "WR", "Active"), {"sin": "atleta"}]}]}


def pronostico():
    horas = ["2026-12-25T%02d:00" % h for h in range(24)]
    return {"hourly": {"time": horas, "temperature_2m": list(range(24)), "precipitation": [0.5] * 24,
                       "precipitation_probability": [10] * 24, "wind_speed_10m": [float(h) for h in range(24)],
                       "wind_gusts_10m": [30.0] * 24}}


class Falsa:
    def __init__(self, les=None, clima=None):
        self.les, self.cli, self.pedidas = les or lesionados(), clima or pronostico(), []

    def pedir(self, url, vigencia_s=0, guardar=True):
        self.pedidas.append(url)
        x = self.les if url == previas.LESIONES else self.cli
        if isinstance(x, Exception):
            raise x
        return x, False, ""


class Previas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = r.abrir(self.tmp)
        r.guardar(self.db, r.leer_espn(dia_espn()), "ESPN", AHORA)

    def tearDown(self):
        self.db.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sede(self, techo="outdoors", ahora=AHORA):
        crudo = {"stadium_id": "CHI98", "roof": techo, "home_qb_name": "Local QB", "away_qb_name": "Visita QB"}
        previas.guardar_sede_qb(self.db, [({"id": "401873141"}, {"crudo": json.dumps(crudo)})], ahora)

    def correr(self, consulta, ahora=AHORA):
        return previas.correr(self.tmp, consulta, ahora, lambda m: None)

    def filas(self, tabla):
        return [json.loads(x[0]) for x in self.db.execute("SELECT datos FROM %s ORDER BY visto" % tabla)]

    def test_guarda_lesiones_qb_y_clima(self):
        self.sede()
        self.assertEqual(self.correr(Falsa()), 0)
        self.assertEqual(self.filas("bajas"), [[["Fulano", "QB", "Out"]]])
        self.assertEqual(self.filas("qb"), [{"local": "Local QB", "visita": "Visita QB"}])
        c = self.filas("clima")[0]
        self.assertEqual((c["viento_mph"], c["temp_f"], c["lluvia_mm"]), (19.5, 18, 2.0))

    def test_solo_guarda_cambios_y_no_se_puede_borrar(self):
        self.sede()
        self.correr(Falsa())
        self.correr(Falsa(), AHORA + timedelta(hours=1))
        self.correr(Falsa(les=lesionados("Questionable")), AHORA + timedelta(hours=2))
        self.assertEqual([x[0][2] for x in self.filas("bajas")], ["Out", "Questionable"])
        self.assertEqual(len(self.filas("clima")), 1)
        for tabla in ("qb", "bajas", "clima"):
            with self.assertRaises(sqlite3.DatabaseError):
                self.db.execute("DELETE FROM " + tabla)

    def test_nada_despues_del_inicio(self):
        despues = INICIO + timedelta(minutes=1)
        self.sede(ahora=despues)
        self.correr(Falsa(), despues)
        self.assertEqual((self.filas("qb"), self.filas("bajas"), self.filas("clima")), ([], [], []))

    def test_techado_no_pide_clima(self):
        self.sede("dome")
        consulta = Falsa()
        self.correr(consulta)
        self.assertEqual(consulta.pedidas, [previas.LESIONES])

    def test_si_una_parte_falla_la_otra_se_guarda(self):
        self.sede()
        self.assertEqual(self.correr(Falsa(les=ErrorFuente("sin red"))), 2)
        self.assertEqual(len(self.filas("clima")), 1)
        self.assertEqual(self.correr(Falsa(clima={"raro": 1})), 2)
        self.assertEqual(len(self.filas("bajas")), 1)

    def test_ver_muestra_lo_guardado_y_los_minutos(self):
        self.sede()
        self.correr(Falsa())
        texto = "\n".join(ver.lineas_de_texto(self.db, AHORA))
        for parte in ("GB @ CHI", "Visita QB / Local QB", "QB: Fulano (Out)", "viento 19.5"):
            self.assertIn(parte, texto)
        self.assertIn("última foto 660 min antes", "\n".join(ver.lineas_de_texto(self.db, INICIO + timedelta(hours=1))))


if __name__ == "__main__":
    unittest.main()
