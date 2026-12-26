import datetime as dt
import shutil
import tempfile
import unittest
from pathlib import Path

from sports.nfl import ajustes, aprendizaje as a, historial as h, jugadores, picks, recolector as r

INICIO = dt.datetime(2026, 12, 27, 18, tzinfo=dt.timezone.utc)
JUEGO = {"id": "9", "inicio": INICIO}


def pick(jugador, linea, p=0.8):
    return {"jugador": jugador, "equipo": "A", "mercado": "recepciones", "lado": "más", "linea": linea, "p": p}


def foto(*lista):
    return {"9": {"lista": list(lista), "anotadores": [{"jugador": "Ana", "equipo": "A", "p1": 0.4, "p2": 0.1}],
                  "jugadores": [{"jugador": "Ana", "equipo": "A", "m": {"recepciones": 4.0}}]}}


class Aprendizaje(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        db = r.abrir(self.tmp)
        db.execute("INSERT INTO partidos(id,inicio,local,visita) VALUES('9',?,'A','B')", (INICIO.isoformat(),))
        db.commit()
        db.close()
        db = h.abrir(self.tmp)
        db.executescript(jugadores.ESQUEMA + ajustes.ESQUEMA)
        db.execute("INSERT INTO partidos(game_id,season,week,gameday,home_team,away_team,home_score,away_score,espn) "
                   "VALUES('g',2026,17,'2026-12-27','A','B',20,10,'9')")
        for e, n, rec in (("A", "Ana", 6), ("B", "Beto", 1)):
            db.execute("INSERT INTO jugadores(game_id,player_id,team,player_display_name,receptions,receiving_tds) "
                       "VALUES('g',?,?,?,?,1)", (n, e, n, rec))
        db.execute("INSERT INTO snaps VALUES(2026,17,'A','caro','WR',0.5,0)")
        db.commit()
        db.close()

    def test_califica_la_ultima_foto_antes_de_empezar(self):
        for cuando, lista in ((-20, [pick("Ana", 99.5)]), (-2, [pick("Ana", 4.5), pick("Caro", 1.5),
                                                               pick("Dani", 1.5)])):
            picks.guardar_fotos(self.tmp, [JUEGO], foto(*lista), INICIO + dt.timedelta(hours=cuando))
        datos, activas = a.resumen(self.tmp)
        # Ana acierta, Caro estuvo en el campo (cero) y falla, Dani no jugó: anulado
        self.assertEqual((datos["total"]["ganados"], datos["total"]["n"], datos["anulados"]), (1, 2, 1))
        self.assertEqual(datos["mercado"]["anota_1"]["ganados"], 1)
        self.assertEqual(datos["mercado"]["anota_2"]["ganados"], 0)
        self.assertEqual(datos["errores"]["recepciones"], {"n": 1, "error": 2.0, "sesgo": 2.0})
        self.assertEqual(activas, {})

    def test_solo_corrige_con_semanas_casos_y_mejora(self):
        casos = lambda semanas, aciertos: [{"semana": (2027, s), "mercado": "recepciones", "p_modelo": 0.85,
                                            "gano": int(i < aciertos)} for s in range(semanas) for i in range(40)]
        self.assertFalse(a.correcciones(casos(6, 26))["recepciones"]["activa"])    # pocas semanas
        self.assertFalse(a.correcciones(casos(10, 34))["recepciones"]["activa"])   # ya estaba bien
        malo = a.correcciones(casos(10, 26))["recepciones"]                        # dice 85%, sale 65%
        self.assertTrue(malo["activa"])
        self.assertLess(a.ajustar(0.85, malo["d"]), 0.80)


if __name__ == "__main__":
    unittest.main()
