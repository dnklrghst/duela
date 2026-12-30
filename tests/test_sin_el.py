import sqlite3
import unittest

from sports.nba import datos, sin_el


class SinEl(unittest.TestCase):
    def test_record_y_quien_hereda(self):
        db = sqlite3.connect(":memory:")
        db.executescript(datos.ESQUEMA)
        for i in range(10):
            pid, falta = str(i), i >= 6
            db.execute("INSERT INTO partidos(id,dia,temporada,tipo,local,visita,pts_local,pts_visita,estado,aviso) "
                       "VALUES(?,?,2027,2,'BOS','NY',?,?,'final','')",
                       (pid, "2026-11-%02d" % (i + 1), 90 if falta else 110, 100))
            for jid, nombre, mins, tiros in (("1", "Al Estrella", 34, 20), ("2", "Beto Banca", 20, 12 if falta else 6),
                                             ("3", "Carlos Igual", 30, 10)):
                if jid == "1" and falta:
                    continue
                db.execute("INSERT INTO jugadores VALUES(?,'BOS',?,?,1,?,10,5,3,1)", (pid, jid, nombre, mins))
                db.execute("INSERT INTO tiros VALUES(?,?,4,?,2,1,2)", (pid, jid, tiros))
        fila = {"bajas": {"BOS": [{"jugador": "Al Estrella", "estado": "Out"}]}}
        x, = sin_el.partido(db, fila, 2027)
        self.assertEqual((x["con"]["g"], x["con"]["p"], x["sin"]["g"], x["sin"]["p"]), (6, 0, 0, 4))
        self.assertEqual(x["tiros"], [{"jugador": "Beto Banca", "con": 6.0, "sin": 12.0, "n": 4}])
        self.assertEqual(x["asist"], [])
        self.assertEqual(sin_el.partido(db, {"bajas": {"BOS": [{"jugador": "Al Estrella", "estado": "Questionable"}]}}, 2027), [])


if __name__ == "__main__":
    unittest.main()
