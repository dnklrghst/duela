import sqlite3
import unittest
from datetime import datetime, timezone

from core import parlay

ANTES = datetime(2027, 3, 1, 15, 0, tzinfo=timezone.utc)
YA = datetime(2027, 3, 2, 15, 0, tzinfo=timezone.utc)


def pierna(pid, p, inicio="2027-03-02T00:00Z"):
    return {"pid": pid, "p": p, "inicio": inicio, "texto": "x", "partido": pid}


class Parlay(unittest.TestCase):
    def test_una_por_partido_y_maximo_cuatro(self):
        ops = [pierna(str(i), .60 + i / 100) for i in range(6)] + [pierna("5", .74), pierna("5", .90), pierna("9", .5)]
        x = parlay.elegir(ops)
        self.assertEqual([c["pid"] for c in x], ["5", "4", "3", "2"])
        self.assertEqual(x[0]["p"], .74)                 # .90 pagaría una miseria
        self.assertEqual(parlay.elegir([pierna("1", .7)]), [])

    def test_piso_de_nhl(self):
        self.assertTrue(parlay.sirve(.74) and not parlay.sirve(.74, 1.30) and parlay.sirve(.70, 1.30))

    def test_guarda_antes_y_califica(self):
        db = sqlite3.connect(":memory:")
        ops = [pierna("1", .7), pierna("2", .6)]
        inicios = [c["inicio"] for c in ops]
        parlay.guardar(db, ANTES, inicios, ops)
        parlay.guardar(db, YA, inicios, [pierna("3", .7), pierna("4", .7)])   # ya empezaron: no cambia
        actual, h = parlay.resumen(db, ANTES, lambda c: None)
        self.assertEqual((actual["dia"], len(actual["piernas"]), h["ultimos"][0]["estado"]), ("2027-03-01", 2, "pendiente"))
        _, h = parlay.resumen(db, YA, lambda c: c["pid"] == "1")
        self.assertEqual(h["ultimos"][0]["estado"], "perdido")
        self.assertEqual((h["total"]["n"], h["total"]["piernas_ganadas"], h["total"]["piernas"]), (1, 1, 2))
        with self.assertRaises(sqlite3.DatabaseError):
            db.execute("DELETE FROM parlays")


if __name__ == "__main__":
    unittest.main()
