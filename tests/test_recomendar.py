import sqlite3
import unittest

from sports.nba import recomendar as r


def fila():
    return {"local": "BOS", "visita": "NY", "linea": {"total": 220.0}, "mercado_margen": 4.0,
            "duela": {"local": 118.0, "visita": 108.0, "margen": 10.0, "total": 226.0,
                      "total_sin_bajas": 226.0, "margen_sin_bajas": 10.0},
            "descanso": {"BOS": {"libres": 1}, "NY": {"libres": 0}}, "equipos": {}}


class Recomendar(unittest.TestCase):
    def test_secciones_y_lados(self):
        x = r.partido(fila())
        total = {y["seccion"]: y for y in x if y["tipo"] == "total"}
        self.assertEqual(total["alta"]["lado"], "más")
        self.assertLess(total["alta"]["linea"], total["oportunidad"]["linea"])
        self.assertGreater(total["alta"]["p"], total["oportunidad"]["p"])
        spread = {y["seccion"]: y for y in x if y["tipo"] == "spread"}
        self.assertEqual(spread["alta"]["equipo"], "BOS")
        self.assertGreater(spread["alta"]["linea"], spread["oportunidad"]["linea"])
        self.assertEqual(len([y for y in x if y["tipo"] == "equipo"]), 4)

    def test_sin_linea_no_falla(self):
        f = fila()
        f["linea"], f["mercado_margen"] = None, None
        self.assertEqual(len(r.partido(f)), 8)

    def test_mejores_maximo_dos_por_partido(self):
        f = fila()
        f["recomienda"] = r.partido(f)
        top = r.mejores([f])
        self.assertEqual(len(top["total"]), 1)
        self.assertEqual(len(top["equipo"]), 2)

    def test_calificacion_usa_la_ultima_antes_de_empezar(self):
        db = sqlite3.connect(":memory:")
        db.executescript(r.ESQUEMA + "CREATE TABLE partidos(id,dia,inicio,local,visita,pts_local,pts_visita,estado,"
                         "caja,aviso); CREATE TABLE jugadores(partido,equipo,nombre,min,pts,reb,ast,triples);")
        db.execute("INSERT INTO partidos VALUES('1','2026-12-28','2026-12-29T00:00Z','BOS','NY',120,100,'final',1,'')")
        db.execute("INSERT INTO jugadores VALUES('1','BOS','Al Uno',30,20,5,5,2)")
        base = [{"tipo": "total", "seccion": "alta", "lado": "más", "linea": 210.5, "p": 0.8, "texto": "t"},
                {"tipo": "spread", "seccion": "alta", "equipo": "NY", "linea": 4.5, "p": 0.8, "texto": "s"},
                {"tipo": "jugador", "seccion": "alta", "equipo": "BOS", "jugador": "Al Uno", "mercado": "pra",
                 "lado": "más", "linea": 25.5, "p": 0.8, "texto": "j"}]
        r.guardar(db, "1", "2026-12-28T20:00:00+00:00", base)
        r.guardar(db, "1", "2026-12-29T01:00:00+00:00", [dict(base[0], linea=300.5)])  # ya empezado: no cuenta
        g = {(x["tipo"], x["seccion"]): x["ganados"] for x in r.resumen(db)["grupos"]}
        self.assertEqual(g, {("total", "alta"): 1, ("spread", "alta"): 0, ("jugador", "alta"): 1})


if __name__ == "__main__":
    unittest.main()
