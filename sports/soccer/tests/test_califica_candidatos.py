import json
import tempfile
import unittest

from sports.soccer import historial, picks, recolector, ventaja


def meter(db, tabla, **x):
    db.execute("INSERT INTO %s(%s) VALUES(%s)" % (tabla, ",".join(x), ",".join("?" * len(x))), list(x.values()))


class CalificaCandidatos(unittest.TestCase):
    def test_usa_la_foto_previa_y_quien_no_jugo_no_cuenta(self):
        with tempfile.TemporaryDirectory() as raiz:
            live, hist = recolector.abrir(raiz), historial.abrir(raiz)
            try:
                live.executescript(picks.ESQUEMA)
                self.assertEqual(ventaja.calificar_candidatos(live, hist)["grupos"], {})
                meter(live, "partidos", id="p", liga="ENG1", inicio="2026-12-28T20:00+00:00", local="A",
                      visita="B", estado="pre")
                foto = {"equipos": [{"que": "esq", "quien": "total", "linea": 9.5, "lado": "menos", "p": 0.7},
                                    {"que": "goles", "quien": "local", "linea": 1.5, "lado": "mas", "p": 0.8}],
                        "jugadores": [{"id": "1", "stat": "tiros", "linea": 1.5, "p": 0.6},
                                      {"id": "9", "stat": "tiros", "linea": 0.5, "p": 0.6}],
                        "anotadores": [{"id": "1", "p": 0.3}]}
                meter(live, "fotos_candidatos", partido="p", visto="2026-12-28T10:00:00+00:00",
                      datos=json.dumps(foto))
                meter(live, "fotos_candidatos", partido="p", visto="2026-12-28T21:00:00+00:00",   # tarde
                      datos=json.dumps(dict(foto, equipos=[])))
                pendiente = ventaja.calificar_candidatos(live, hist)
                self.assertEqual((pendiente["fotografiados"], pendiente["partidos"]), (1, 0))
                meter(hist, "partidos", liga="ENG1", temporada=2026, fecha="2026-12-28", local="A", visita="B",
                      goles_local=2, goles_visita=0, esquinas_local=6, esquinas_visita=5)
                sin = ventaja.calificar_candidatos(live, hist)
                self.assertEqual(sin["sin_jugadores"], 1)
                meter(hist, "jugadores", liga="ENG1", fecha="2026-12-28", local="A", visita="B", equipo="A",
                      player_id="1", minutos=90, goles=0, tiros=3)
                res = ventaja.calificar_candidatos(live, hist)
            finally:
                live.close()
                hist.close()
        g = res["grupos"]
        self.assertEqual({k: (v["n"], v["paso"]) for k, v in g.items()},
                         {"esquinas": (1, 0.0), "goles": (1, 100.0), "jugador tiros": (1, 100.0),
                          "anotador": (1, 0.0)})
        self.assertEqual(res["anulados"], 1)


if __name__ == "__main__":
    unittest.main()
