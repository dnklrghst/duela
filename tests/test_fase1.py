import sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.fuentes import Consulta, ErrorFuente  # noqa: E402
from sports.nba import datos  # noqa: E402


def lado(cual, abrev, pts):
    return {"homeAway": cual, "score": str(pts), "team": {"abbreviation": abrev, "displayName": abrev + " Team"},
            "linescores": [{"value": pts // 4}] * 3 + [{"value": pts - 3 * (pts // 4)}]}


def marcador(final):
    return {"events": [{"id": "1", "date": "2026-12-23T00:00Z", "season": {"year": 2027, "type": 2},
                        "status": {"type": {"completed": final, "state": "post" if final else "pre"}},
                        "competitions": [{"competitors": [lado("home", "AAA", 110), lado("away", "BBB", 101)],
                                          "odds": [{"details": "AAA -5.5", "spread": -5.5, "overUnder": 220.5}]}]}]}


CAJA = {"boxscore": {"players": [{"team": {"abbreviation": e}, "statistics": [{"names": ["MIN", "PTS", "3PT"],
        "athletes": [{"athlete": {"id": e, "displayName": e}, "starter": True, "stats": ["30", str(p), "3-7"]}]}]}
        for e, p in (("AAA", 110), ("BBB", 101))]}}

AHORA = datetime(2026, 12, 23, 20, tzinfo=timezone.utc)


def bajar(url, espera):
    if "summary" in url:
        return CAJA
    if "injuries" in url:
        return {"injuries": [{"displayName": "AAA Team", "injuries": [{"athlete": {"displayName": "X"}, "status": "Out"}]}]}
    return marcador("20261223" not in url)


class Fase1(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())

    def test_carga_completa(self):
        c = Consulta(self.t / "c", pausa=0, bajar=bajar)
        r = datos.actualizar(self.t, c, {"temporadas_historial": 0, "dias_por_corrida": 1}, AHORA, {})
        self.assertEqual(r["partidos"][0]["bajas"]["AAA"][0]["jugador"], "X")
        self.assertEqual(r["partidos"][0]["linea"]["total"], 220.5)
        self.assertTrue(all(f["estado"] == "ok" for f in r["fuentes"]))

    def test_caja_y_cuartos_cuadran(self):
        db = datos.abrir(self.t)
        datos.guardar_partidos(db, datos.leer_marcador(marcador(True), AHORA.date()), AHORA)
        self.assertEqual(datos.cargar_cajas(db, Consulta(self.t / "c", pausa=0, bajar=bajar), 5), 1)
        self.assertEqual(db.execute("SELECT aviso FROM partidos").fetchone()[0], "")
        self.assertEqual(db.execute("SELECT triples FROM jugadores").fetchone()[0], 3)

    def test_no_insiste_si_bloquean_y_usa_ultimo_dato(self):
        llamadas = []

        def falla(url, espera):
            llamadas.append(url)
            raise HTTPError(url, 429, "x", {}, None)

        bueno = Consulta(self.t / "c", pausa=0, bajar=lambda u, e: {"a": 1})
        bueno.pedir("https://x.test/a")
        c = Consulta(self.t / "c", pausa=0, bajar=falla)
        self.assertEqual(c.pedir("https://x.test/a")[:2], ({"a": 1}, True))
        with self.assertRaises(ErrorFuente):
            c.pedir("https://x.test/b")
        self.assertEqual(len(llamadas), 1)

    def test_sin_fuentes_conserva_lo_anterior(self):
        def falla(url, espera):
            raise OSError("sin red")

        previo = {"partidos": [{"local": "Z"}], "datos_de": "antes"}
        r = datos.actualizar(self.t, Consulta(self.t / "c", pausa=0, bajar=falla),
                             {"temporadas_historial": 0, "dias_por_corrida": 1}, AHORA, previo)
        self.assertEqual((r["partidos"], r["datos_de"]), (previo["partidos"], "antes"))


if __name__ == "__main__":
    unittest.main()
