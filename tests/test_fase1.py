import sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.fuentes import Consulta, ErrorFuente  # noqa: E402
from sports.nba import datos, oficial, periodos  # noqa: E402

SIN_PDF = lambda ahora: (None, "sin red")  # noqa: E731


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
    if "roster" in url:
        return {"team": {"abbreviation": "AAA"}, "athletes": [{"id": 1, "displayName": "Y"}]}
    if "injuries" in url:
        return {"injuries": [{"displayName": "AAA Team", "injuries": [{"athlete": {"displayName": "X"}, "status": "Out"}]}]}
    return marcador("20261223" not in url)


class Fase1(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())

    def test_carga_completa(self):
        c = Consulta(self.t / "c", pausa=0, bajar=bajar)
        r = datos.actualizar(self.t, c, {"temporadas_historial": 0, "dias_por_corrida": 1}, AHORA, {}, bajar_oficial=SIN_PDF)
        self.assertEqual(r["partidos"][0]["bajas"]["AAA"][0]["jugador"], "X")
        self.assertEqual(r["partidos"][0]["linea"]["total"], 220.5)
        self.assertTrue(all(f["estado"] == "ok" for f in r["fuentes"] if "ESPN partidos" in f["nombre"]))

    def test_conserva_la_linea_al_empezar(self):
        db = datos.abrir(self.t)
        datos.guardar_partidos(db, datos.leer_marcador(marcador(False), AHORA.date()), AHORA)
        self.assertEqual(datos.ultima_linea(db, {"id": "1", "linea": None})["total"], 220.5)

    def test_lee_reporte_oficial(self):
        r = oficial.leer_texto("12/23/2026 07:00 (ET) CHA@ORL Charlotte Hornets Diabate, Moussa Out Injury/Illness "
                               "- Strain Udeh Jr., Ernest Questionable - Orlando Magic NOT YET SUBMITTED")
        dia = r["2026-12-23"]
        self.assertEqual([x["jugador"] for x in dia["Charlotte Hornets"]], ["Moussa Diabate", "Ernest Udeh Jr."])
        self.assertIsNone(dia["Orlando Magic"])

    def test_minutos_y_puntos_por_periodo(self):
        jugada = lambda t, q, **k: dict({"period": {"number": q}, "clock": {"displayValue": t},
                                         "type": {"text": "x"}, "team": {"id": "1"}}, **k)
        resumen = {"boxscore": {"players": [{"team": {"id": "1", "abbreviation": "AAA"}, "statistics": [
                   {"athletes": [{"athlete": {"id": "a"}, "starter": True}]}]}]},
                   "plays": [jugada("11:00", 1, scoringPlay=True, scoreValue=3, shootingPlay=True, pointsAttempted=3),
                             jugada("6:00", 1, type={"text": "Substitution"},
                                    participants=[{"athlete": {"id": "b"}}, {"athlete": {"id": "a"}}]),
                             jugada("0.0", 1)]}
        filas, seg = periodos.leer_periodos(resumen)
        self.assertEqual((filas[0][2], seg[("a", 1)], seg[("b", 1)]), (3, 360, 360))

    def test_linea_del_mercado(self):
        self.assertEqual(datos.margen_mercado({"detalle": "LAL -3.5"}, "LAL", "DEN"), 3.5)
        self.assertEqual(datos.margen_mercado({"detalle": "DEN -3.5"}, "LAL", "DEN"), -3.5)

    def test_descanso_y_viaje(self):
        db = datos.abrir(self.t)
        db.execute("INSERT INTO partidos(id,dia,local,visita,estado) VALUES('9','2026-12-22','BOS','NY','final')")
        r = datos.contexto.descanso(db, "NY", "NY", AHORA.date())
        self.assertEqual((r["libres"], r["en_6_dias"]), (0, 1))
        self.assertTrue(250 < r["km"] < 350)

    def test_salta_eventos_sin_abreviatura(self):
        raro = marcador(True)
        del raro["events"][0]["competitions"][0]["competitors"][1]["team"]["abbreviation"]
        self.assertEqual(datos.leer_marcador(raro, AHORA.date()), [])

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
                             {"temporadas_historial": 0, "dias_por_corrida": 1}, AHORA, previo, bajar_oficial=SIN_PDF)
        self.assertEqual((r["partidos"], r["datos_de"]), (previo["partidos"], "antes"))


if __name__ == "__main__":
    unittest.main()
