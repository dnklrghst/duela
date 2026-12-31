import json
import sqlite3
import unittest

from sports.nba import aprendizaje as a
from sports.nba import datos, picks
from tests.test_picks import CFG, liga


def base():
    db = sqlite3.connect(":memory:")
    db.executescript(datos.ESQUEMA)
    db.executescript(a.ESQUEMA)
    return db


def pick(jugador, linea, lado="más", p=0.8):
    return {"jugador": jugador, "equipo": "BOS", "mercado": "pr", "lado": lado, "linea": linea, "p": p,
            "seccion": "alta", "calidad": "A"}


def casos(n_dias, por_dia, aciertos, p=0.85):
    return [{"dia": "2026-11-%02d" % (d + 1), "mercado": "pts", "p": p, "p_modelo": p,
             "gano": int(i < aciertos)} for d in range(n_dias) for i in range(por_dia)]


class Aprendizaje(unittest.TestCase):
    def test_califica_la_ultima_lista_antes_de_empezar(self):
        db = base()
        db.execute("INSERT INTO partidos(id,dia,inicio,local,visita,estado,caja) VALUES"
                   "('1','2026-12-01','2026-12-02T00:00Z','BOS','NY','final',1)")
        for cuando, lista in (("2026-12-01T12:00:00+00:00", [pick("Ana", 50.5)]),
                              ("2026-12-01T20:00:00+00:00", [pick("Ana", 10.5), pick("Beto", 5.5)]),
                              ("2026-12-02T01:00:00+00:00", [pick("Ana", 99.5)])):
            db.execute("INSERT INTO candidatos VALUES('1',?,?)", (cuando, json.dumps(lista)))
        db.execute("INSERT INTO jugadores VALUES('1','BOS','9','Ana',1,30,12,4,0,0)")
        a.guardar_proyeccion(db, "1", "2026-12-01T20:00:00+00:00",
                             [{"equipo": "BOS", "jugador": "Ana", "min": 34, "curvas": {"pts": {"m": 15}}}])
        r = a.resumen(db)
        self.assertEqual((r["total"]["ganados"], r["total"]["n"], r["anulados"]), (1, 1, 1))
        self.assertEqual(r["ultimos"][0]["real"], 16)
        self.assertEqual(r["jugadores"]["pts"], {"n": 1, "error": 3.0, "sesgo": -3.0})

    def test_autopsia_dice_por_que_fallo(self):
        db = base()
        db.execute("INSERT INTO partidos(id,dia,inicio,local,visita,pts_local,pts_visita,estado,caja) VALUES"
                   "('1','2026-12-01','2026-12-02T00:00Z','BOS','NY',130,100,'final',1)")
        cuando = "2026-12-01T20:00:00+00:00"
        nombres = ("Banca", "Cerca", "Lejos", "Gano")
        db.execute("INSERT INTO candidatos VALUES('1',?,?)",
                   (cuando, json.dumps([pick(n, 20.5) for n in nombres])))
        for i, (n, mins, pts) in enumerate((("Banca", 22, 9), ("Cerca", 34, 20), ("Lejos", 33, 8), ("Gano", 34, 30))):
            db.execute("INSERT INTO jugadores VALUES('1','BOS',?,?,1,?,?,0,0,0)", (str(i), n, mins, pts))
        a.guardar_proyeccion(db, "1", cuando,
                             [{"equipo": "BOS", "jugador": n, "min": 34, "curvas": {}} for n in nombres])
        r = a.resumen(db)["autopsia"]
        self.assertEqual((r["n"], r["fallos"]), (4, 3))
        self.assertEqual((r["causas"]["paliza"], r["causas"]["poquito"], r["causas"]["estimacion"]), (1, 1, 1))
        self.assertEqual(r["distintos"], {"n": 1, "ganados": 0})
        self.assertEqual(r["lados"]["más"], {"n": 4, "ganados": 1})
        self.assertEqual(r["ayer"], {"n": 4, "ganados": 1, "dia": "2026-12-01"})

    def test_los_picks_guardados_no_se_cambian(self):
        db = base()
        db.execute("INSERT INTO candidatos VALUES('1','x','[]')")
        for orden in ("DELETE FROM candidatos", "UPDATE candidatos SET datos='y'"):
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute(orden)

    def test_solo_corrige_con_muestra_y_mejora(self):
        self.assertFalse(a.correcciones(casos(10, 10, 6))["pts"]["activa"])      # pocas fechas
        self.assertFalse(a.correcciones(casos(20, 20, 17))["pts"]["activa"])     # ya estaba bien
        malo = a.correcciones(casos(20, 20, 13))["pts"]                          # dice 85%, sale 65%
        self.assertTrue(malo["activa"])
        self.assertLess(a.ajustar(0.85, malo["d"]), 0.80)

    def test_la_correccion_llega_a_los_picks(self):
        proy, hist = liga()
        args = (proy, hist, {}, "BOS", "NY", {}, 3, CFG, {})
        antes, despues = picks.partido(*args), picks.partido(*args, ajustes={k: -0.5 for k in a.PARTES})
        self.assertTrue(despues["lista"])
        self.assertTrue(all(c["p"] < c["p_modelo"] for c in despues["lista"]))
        self.assertTrue(all(abs(c["p"] - c["p_modelo"] - c["subida"]) < 0.0011 for c in antes["lista"]))
        self.assertTrue(all(c["subida"] == 0 for c in despues["lista"]))  # nunca las dos a la vez


if __name__ == "__main__":
    unittest.main()
