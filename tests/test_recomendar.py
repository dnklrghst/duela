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
        self.assertLessEqual(total["alta"]["linea"], total["oportunidad"]["linea"])
        self.assertGreaterEqual(total["alta"]["p"], total["oportunidad"]["p"])
        spread = {y["seccion"]: y for y in x if y["tipo"] == "spread"}
        self.assertEqual(spread["alta"]["equipo"], "BOS")
        self.assertGreaterEqual(spread["alta"]["linea"], spread["oportunidad"]["linea"])
        self.assertEqual(len([y for y in x if y["tipo"] == "equipo"]), 4)

    def test_lo_que_no_suma_es_solo_dato(self):
        f = fila()
        f["equipos"] = {"BOS": {"ataque": 110, "defensa": 120, "lugar": {"ataque": 25}},
                        "NY": {"ataque": 120, "defensa": 110, "lugar": {"ataque": 3}}}
        sin = r.partido(fila())
        con = r.partido(f)
        for a, b in zip(sin, con):
            self.assertEqual((a["texto"], a["fuerza"], a["favor"], a["contra"]),
                             (b["texto"], b["fuerza"], b["favor"], b["contra"]))
        self.assertTrue(all(y["datos"] for y in con if y["tipo"] in ("spread", "equipo")))

    def test_sin_argumentos_decide_la_proyeccion(self):
        f = fila()
        f["descanso"] = {}
        f["duela"] = dict(f["duela"], margen=3.5, margen_sin_bajas=3.5)   # Duela apenas a favor de la visita
        spread = [y for y in r.spread(f, r.CFG)]
        self.assertEqual({(y["equipo"], y["fuerza"]) for y in spread}, {("NY", 0.01)})
        f["duela"]["local"] = 111.5   # la línea le da 112
        local = [y for y in r.equipos(f, r.CFG) if y["equipo"] == "BOS"]
        self.assertEqual({y["lado"] for y in local}, {"menos"})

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
                         "caja,aviso,cuartos_local,cuartos_visita); CREATE TABLE jugadores(partido,equipo,nombre,min,pts,reb,ast,triples);")
        db.execute("INSERT INTO partidos VALUES('1','2026-12-28','2026-12-29T00:00Z','BOS','NY',120,100,'final',1,'','30,30,30,30','25,25,25,25')")
        db.execute("INSERT INTO jugadores VALUES('1','BOS','Al Uno',30,20,5,5,2)")
        base = [{"tipo": "total", "seccion": "alta", "lado": "más", "linea": 210.5, "p": 0.8, "texto": "t"},
                {"tipo": "spread", "seccion": "alta", "equipo": "NY", "linea": 4.5, "p": 0.8, "texto": "s"},
                {"tipo": "jugador", "seccion": "alta", "equipo": "BOS", "jugador": "Al Uno", "mercado": "pra",
                 "lado": "más", "linea": 25.5, "p": 0.8, "texto": "j"}]
        r.guardar(db, "1", "2026-12-28T20:00:00+00:00", base)
        r.guardar(db, "1", "2026-12-29T01:00:00+00:00", [dict(base[0], linea=300.5)])  # ya empezado: no cuenta
        g = {(x["tipo"], x["seccion"]): x["ganados"] for x in r.resumen(db)["grupos"]}
        self.assertEqual(g, {("total", "alta"): 1, ("spread", "alta"): 0, ("jugador", "alta"): 1})

    def test_lineas_alternas_no_se_alejan_de_la_principal(self):
        x = r.partido(fila())
        for y in x:
            if y["tipo"] == "total":
                self.assertLessEqual(abs(y["linea"] - 220.0), r.CFG["alt_total"] + 0.5)
            elif y["tipo"] == "spread":
                self.assertLessEqual(abs(y["linea"] + 4.0), r.CFG["alt_spread"] + 0.5)
            elif y["tipo"] == "equipo":
                principal = 112.0 if y["equipo"] == "BOS" else 108.0
                self.assertLessEqual(abs(y["linea"] - principal), r.CFG["alt_equipo"] + 0.5)

    def test_mitad_y_cuarto(self):
        f = fila()
        t = lambda n, m, tot: {"t": n, "margen": m, "total": tot}
        f["duela"]["tramos"] = {"mitades": [t("1ª mitad", 6.0, 113.0)], "cuartos": [t("1C", 3.0, 57.0)]}
        x = r.periodos(f, r.CFG)
        ganador = [y for y in x if y["mercado"] == "ganador"]
        self.assertEqual([y["equipo"] for y in ganador], ["BOS", "BOS"])
        self.assertTrue(all(0.5 < y["p"] < 0.85 for y in ganador))
        self.assertEqual({y["tramo"] for y in x}, {"1ª mitad", "1er cuarto"})
        self.assertEqual(r._resultado(ganador[0], "BOS", "NY", 0, 0, {}, [[30, 30], [25, 25]]), 1)
        total = dict(tipo="periodo", tramo="1er cuarto", mercado="total", lado="más", linea=56.5)
        self.assertEqual(r._resultado(total, "BOS", "NY", 0, 0, {}, [[30], [25]]), 0)

    def test_la_linea_sube_hasta_que_pague(self):
        curva = {"k": 0, "s": [950, 900, 760, 600, 400], "u": [3, 4, 1, 5, 3, 2, 4, 3]}
        c = {"jugador": "Ana", "mercado": "reb", "lado": "más", "linea": 1.5, "p": 0.9, "necesita_min": 10,
             "historial": [7, 8], "contradice": False}
        x = r.opciones_linea(c, curva, (0.55, 0.83))  # la de .90 casi no paga: fuera; las de .76 y .60 compiten
        self.assertEqual([(y["linea"], y["p"]) for y in x], [(2.5, 0.76), (3.5, 0.6)])
        self.assertEqual((x[0]["historial"], x[0]["necesita_min"]), ([6, 8], 15))
        self.assertEqual(r.opciones_linea(c, curva, (0.62, 0.70)), [])  # de .76 salta a .60: no hay línea ahí

    def test_parlays_reparten_entre_partidos(self):
        pick = lambda j, p, s: {"jugador": j, "p": p, "seccion": s, "lado": "más", "linea": 1.5, "mercado": "reb",
                                "calidad": "A", "momio_min": 1.2}
        filas = [{"local": "L%d" % i, "visita": "V%d" % i, "picks": {"lista": [
            pick("a%d" % i, 0.9 - i / 100, "alta"), pick("b%d" % i, 0.88, "alta"),
            pick("c%d" % i, 0.7, "oportunidad")]}} for i in range(4)]
        x = r.parlays(filas)
        self.assertEqual(len({c["partido"] for c in x["alta"]["piernas"]}), 4)
        self.assertEqual(len(x["oportunidad"]["piernas"]), 4)
        self.assertAlmostEqual(x["oportunidad"]["p"], 0.7 ** 4, places=2)
        dos = r.parlays(filas[:2])
        self.assertEqual(len(dos["alta"]["piernas"]), 4)

    def test_escalera_no_se_aleja_de_la_linea(self):
        x = r.escalera(fila())
        total = [y for y in x if y["tipo"] == "total"]
        self.assertTrue(all(abs(y["linea"] - 220.5) <= r.CFG["alt_total"] for y in total))
        mas = {y["linea"]: y["p"] for y in total if y["lado"] == "más"}
        self.assertGreater(mas[216.5], mas[224.5])
        spread = {y["linea"]: y["p"] for y in x if y["tipo"] == "spread" and y["equipo"] == "BOS"}
        self.assertGreater(spread[-1.5], spread[-7.5])

    def test_historial_de_parlays(self):
        db = sqlite3.connect(":memory:")
        db.executescript("CREATE TABLE partidos(id,dia,inicio,local,visita,pts_local,pts_visita,estado,caja,aviso,"
                         "cuartos_local,cuartos_visita); CREATE TABLE jugadores(partido,equipo,nombre,min,pts,reb,ast,triples);")
        db.execute("INSERT INTO partidos VALUES('1','d','2026-12-29T00:00Z','BOS','NY',120,100,'final',1,'','','')")
        db.execute("INSERT INTO jugadores VALUES('1','BOS','Ana',30,20,5,2,3)")
        pierna = dict(tipo="jugador", partido="NY @ BOS", texto="Ana", p=0.8, seccion="alta", momio_min=1.3,
                      jugador="Ana", equipo="BOS", mercado="tri", lado="más", linea=2.5)
        total = dict(tipo="total", partido="NY @ BOS", texto="Total", p=0.9, seccion="alta", momio_min=1.1,
                     lado="menos", linea=230.5)
        ids = {"NY @ BOS": "1"}
        r.guardar_parlays(db, "d", "2026-12-28T20:00:00+00:00", {"alta": {"p": 0.72, "piernas": [pierna, total]}}, ids)
        # la versión guardada ya empezado el partido no cuenta
        r.guardar_parlays(db, "d", "2026-12-29T01:00:00+00:00", {"alta": {"p": 0.5, "piernas": [total]}}, ids)
        x = r.historial_parlays(db)
        self.assertEqual(x["tipos"]["alta"], {"n": 1, "ganados": 1, "piernas": 2, "piernas_ganadas": 2, "dicho": 72})
        with self.assertRaises(sqlite3.DatabaseError):
            db.execute("DELETE FROM parlays")


if __name__ == "__main__":
    unittest.main()
