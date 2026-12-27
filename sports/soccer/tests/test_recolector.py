"""Armado a mano con las claves que se espera que mande ESPN; falta confirmarlo con la fuente real."""
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from core.fuentes import ErrorFuente
from sports.soccer import espn
from sports.soccer import recolector as r

AHORA = datetime(2026, 12, 27, 15, 0, tzinfo=timezone.utc)


def evento(pid="1", estado="pre", final=False, inicio="2026-12-28T01:00Z", odds=True):
    def m(momio, linea=None):
        return {"close": dict({"odds": momio}, **({"line": linea} if linea else {}))}
    linea = {"provider": {"name": "Casa X"}, "overUnder": 2.5,
             "moneyline": {"home": m("-120"), "draw": m("+250"), "away": m("+300")},
             "total": {"over": m("-110", "o2.5"), "under": m("-110", "u2.5")}}
    lados = [{"homeAway": "home", "team": {"displayName": "Club America"}, "score": "1"},
             {"homeAway": "away", "team": {"displayName": "Equipo Raro"}, "score": "0"}]
    return {"id": pid, "date": inicio, "status": {"type": {"state": estado, "completed": final}},
            "competitions": [{"competitors": lados, "odds": [linea] if odds else []}]}


DETALLE = {"rosters": [{"team": {"displayName": "Club America"}, "roster": [
    {"starter": True, "athlete": {"displayName": "Titular"}, "position": {"abbreviation": "F"}},
    {"starter": False, "athlete": {"displayName": "Suplente"}}]}],
    "pickcenter": [{"provider": {"name": "Casa X"}, "overUnder": 3.5, "overOdds": -105, "underOdds": -115,
                    "drawOdds": {"moneyLine": 280}}]}


class Falsa:
    def __init__(self, eventos, error=None):
        self.eventos, self.error = eventos, error

    def pedir(self, url, vigencia_s=0, guardar=True):
        if self.error:
            raise self.error
        if "summary" in url:
            return DETALLE, False, ""
        return {"events": self.eventos if "/mex.1/" in url else []}, False, ""


class Recolector(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dicho = []

    def correr(self, consulta, ahora=AHORA):
        return r.recolectar(self.tmp, consulta, ahora, self.dicho.append, lambda: 0)

    def filas(self, sql):
        db = sqlite3.connect(str(self.tmp / "datos" / "soccer.sqlite"))
        try:
            return db.execute(sql).fetchall()
        finally:
            db.close()

    def test_guarda_linea_y_alineacion_sin_duplicar(self):
        for _ in range(2):
            self.assertEqual(self.correr(Falsa([evento()])), 0)
        self.assertEqual(self.filas("SELECT ml_local,ml_empate,ml_visita,total FROM lineas"), [(-120, 250, 300, 2.5)])
        self.assertEqual(self.filas("SELECT tipo,equipo FROM previas"), [("alineacion", "América")])
        self.assertNotIn("Casa X", self.filas("SELECT crudo FROM lineas")[0][0])
        self.assertIn("SOCCER Liga MX: 1 partidos próximos, 1 con línea, 1 con alineación, 0 con bajas, 0 líneas "
                      "nuevas.", self.dicho)
        self.assertIn("SOCCER sin emparejar (Liga MX): Equipo Raro", self.dicho)

    def test_usa_la_linea_del_detalle_si_el_calendario_no_trae(self):
        self.correr(Falsa([evento(odds=False)]))
        self.assertEqual(self.filas("SELECT total,precio_over,ml_empate,ml_local FROM lineas"),
                         [(3.5, -105, 280, None)])

    def test_nada_se_guarda_de_un_partido_empezado(self):
        self.correr(Falsa([evento(inicio="2026-12-27T14:00Z"), evento("2", "in")]))
        self.assertEqual(self.filas("SELECT COUNT(*) FROM lineas"), [(0,)])
        self.assertEqual(self.filas("SELECT COUNT(*) FROM previas"), [(0,)])

    def test_lineas_no_se_modifican_ni_borran(self):
        self.correr(Falsa([evento()]))
        for sql in ("UPDATE lineas SET total=9", "DELETE FROM lineas"):
            with self.assertRaises(sqlite3.DatabaseError):
                self.filas(sql)

    def test_fuente_bloqueada(self):
        self.assertEqual(self.correr(Falsa([], ErrorFuente("403", 403))), 1)
        self.assertIn("SOCCER Liga MX: la fuente no respondió.", self.dicho)

    def test_pide_meses_y_nunca_rangos(self):
        pedidas = []

        class Apunta(Falsa):
            def pedir(self, url, vigencia_s=0, guardar=True):
                pedidas.append(url)
                return super().pedir(url)
        self.correr(Apunta([evento()]))
        calendarios = [u for u in pedidas if "/mex.1/scoreboard" in u]
        self.assertEqual([u.split("dates=")[1] for u in calendarios], ["202612", "202701"])
        self.assertTrue(all("limit=500" in u for u in calendarios))

    def test_si_falla_un_mes_se_guarda_el_otro(self):
        class Medio(Falsa):
            def pedir(self, url, vigencia_s=0, guardar=True):
                if url.endswith("202701"):
                    raise ErrorFuente("error 400", 400)
                return super().pedir(url)
        self.assertEqual(self.correr(Medio([evento()])), 2)
        self.assertEqual(self.filas("SELECT COUNT(*) FROM lineas"), [(1,)])

    def test_no_guarda_partidos_fuera_de_la_ventana(self):
        self.correr(Falsa([evento(inicio="2027-01-20T01:00Z")]))
        self.assertEqual(self.filas("SELECT COUNT(*) FROM partidos"), [(0,)])

    def test_resultados_solo_90_minutos(self):
        normal, penales = evento("1", "post", True), evento("2", "post", True)
        penales["status"]["type"]["name"] = "STATUS_FINAL_PEN"
        normal["competitions"][0]["competitors"][0]["statistics"] = [{"name": "wonCorners", "displayValue": "7"}]
        salida = espn.leer_resultados({"events": [normal, penales]})
        self.assertEqual([x["datos"] for x in salida],
                         [{"goles_local": 1, "goles_visita": 0, "esquinas_local": 7}])


if __name__ == "__main__":
    unittest.main()
