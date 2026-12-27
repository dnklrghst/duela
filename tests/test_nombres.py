import sqlite3
import unittest

from sports.nba import datos, oficial


class Nombres(unittest.TestCase):
    def test_apellido_con_guion_partido_en_dos_renglones(self):
        for guion in ("-\n", "- ", "\u2010", "-"):
            r = oficial.leer_texto("12/27/2026 03:30 (ET) OKC@HOU Oklahoma City Thunder Gilgeous%sAlexander, Shai Out "
                                   "Injury/Illness - Right Ankle Sprain" % guion)
            self.assertEqual(r["2026-12-27"]["Oklahoma City Thunder"][0]["jugador"], "Shai Gilgeous-Alexander")

    def test_nombre_cortado_se_iguala_con_la_plantilla(self):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE plantillas(equipo TEXT, id TEXT, nombre TEXT, posicion TEXT)")
        for n in ("Shai Gilgeous-Alexander", "Jalen Williams", "Jaylin Williams", "Kenrich Williams"):
            db.execute("INSERT INTO plantillas VALUES('OKC',?,?,'')", (n, n))
        baja = lambda n: {"jugador": n, "estado": "Out", "fuente": "NBA oficial"}
        lista, dudosos = datos.con_plantilla(db, "OKC", [baja("Shai Alexander"), baja("Jalen Williams"),
                                                          baja("Nadie Conocido"), baja("Shai Gilgeous")])
        self.assertEqual([x["jugador"] for x in lista],
                         ["Shai Gilgeous-Alexander", "Jalen Williams", "Nadie Conocido", "Shai Gilgeous"])
        self.assertEqual(dudosos, ["Shai Gilgeous"])


if __name__ == "__main__":
    unittest.main()
