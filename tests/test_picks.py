import json
import random
import sqlite3
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np

from sports.nba import datos, picks

CFG = dict(picks.CFG, simulaciones=4000)


def liga():
    r, hist = random.Random(1), {}
    for eq, rival in (("BOS", "NY"), ("NY", "BOS")):
        for n in range(8):
            jid = eq + str(n)
            for g in range(30):
                mins = 34 - 3 * n + r.randint(-3, 3)
                fga, tpa = round(mins * 0.45), round(mins * 0.18)
                fgm, tri = round(fga * 0.47), round(tpa * 0.35)
                hist.setdefault(jid, []).append(dict(
                    dia=(date(2026, 11, 1) + timedelta(days=2 * g)).isoformat(), pid=str(g), eq=eq, rival=rival,
                    min=mins, pts=2 * fgm + tri + 3, reb=r.randint(2, 8), ast=r.randint(1, 7), tri=tri,
                    fgm=fgm, fga=fga, tpa=tpa, ftm=3, fta=4))
    proy = SimpleNamespace(dia=date(2027, 1, 1),
                           plantillas={e: {e + str(n): "%s %d" % (e, n) for n in range(8)} for e in ("BOS", "NY")})
    proy.activos = lambda e: {j: 20.0 for j in proy.plantillas[e]}
    return proy, hist


class Subida(unittest.TestCase):
    def test_solo_sube_las_altas_y_no_pasa_del_tope(self):
        cfg = picks.CFG
        self.assertEqual(picks.subir(0.60, "pts", cfg), (0.60, 0))
        self.assertEqual(picks.subir(0.85, "tri", cfg), (0.85, 0))
        self.assertAlmostEqual(picks.subir(0.80, "pts", cfg)[0], 0.83)
        self.assertAlmostEqual(picks.subir(0.94, "reb", cfg)[0], cfg["alta_max"])


class Picks(unittest.TestCase):
    def test_combinados_cuadran_y_curva_vale_para_lineas(self):
        _, hist = liga()
        sim = picks.mercados(picks.simular(hist["BOS0"], CFG, np.random.default_rng(1)))
        self.assertTrue((sim["pra"] == sim["pts"] + sim["reb"] + sim["ast"]).all())
        c = picks.curva(sim["pts"])
        self.assertAlmostEqual(c["s"][3] / 1000, (sim["pts"] > c["k"] + 3).mean(), places=2)

    def test_baja_sube_minutos_y_queda_explicada(self):
        proy, hist = liga()
        for j in hist:  # el ausente jugó siempre: sus estadísticas recientes no reflejan la baja
            self.assertTrue(hist[j])
        args = (proy, hist, {}, "BOS", "NY")
        sano = picks.partido(*args, {}, 3, CFG, {})
        baja = picks.partido(*args, {"BOS": [{"jugador": "BOS 0", "estado": "Out"}]}, 3, CFG, {})
        minutos = lambda x: {j["jugador"]: j["min"] for j in x["jugadores"]}
        self.assertGreater(minutos(baja)["BOS 1"], minutos(sano)["BOS 1"] + 2)
        self.assertNotIn("BOS 0", minutos(baja))
        self.assertIn(["BOS 0", "no juega (out)"], baja["embudo"]["descartados"])
        self.assertTrue(any(c["causa"] and "baja de BOS 0" in c["causa"] for c in baja["lista"]))
        self.assertTrue(all(c["momio_min"] > 1 and not c["calibrado"] for c in baja["lista"]))
        json.dumps(baja)

    def test_el_reparto_quita_minutos_cuando_vuelve_alguien(self):
        _, hist = liga()
        hist["BOS0"] = hist["BOS0"][:-5]  # faltó la mitad de los últimos 10
        ids = {str(g) for g in range(20, 30)}
        rng = np.random.default_rng(1)
        vuelve = picks.reparto_bajas(hist, "BOS", {"BOS0": 1.0}, ids, rng, 10)[0]
        falta = picks.reparto_bajas(hist, "BOS", {"BOS0": 0.0}, ids, rng, 10)[0]
        self.assertLess(vuelve.mean(), 0)
        self.assertGreater(falta.mean(), 0)

    def test_cambio_de_rotacion(self):
        cfg = picks.CFG
        estable = np.array([30.0] * 20)
        self.assertIsNone(picks.cambio_de_rol(estable, 30, cfg))
        self.assertEqual(picks.cambio_de_rol(np.array([18.0] * 17 + [30, 31, 32]), 20, cfg), 31)
        self.assertIsNone(picks.cambio_de_rol(np.array([18.0] * 17 + [30, 18, 32]), 20, cfg))

    def test_los_puntos_se_acercan_al_marcador(self):
        proy, hist = liga()
        total = lambda x: sum(j["curvas"]["pts"]["m"] for j in x["jugadores"] if j["equipo"] == "BOS")
        bajo = picks.partido(proy, hist, {}, "BOS", "NY", {}, 3, CFG, {}, puntos=(80, 80))
        alto = picks.partido(proy, hist, {}, "BOS", "NY", {}, 3, CFG, {}, puntos=(140, 140))
        self.assertGreater(total(alto), total(bajo) + 10)

    def test_comparacion_contra_la_casa(self):
        db = sqlite3.connect(":memory:")
        db.executescript(datos.ESQUEMA)
        db.execute("INSERT INTO partidos(id,local,visita,pts_local,pts_visita,estado) VALUES('1','BOS','NY',110,100,'final')")
        d = {"proyeccion": {"margen": 8, "total": 220}, "linea": {"detalle": "BOS -3.5", "total": 215}}
        db.execute("INSERT INTO proyecciones VALUES('1','2026-12-01',?)", (json.dumps(d),))
        x = datos.contra_mercado(db)
        self.assertEqual((x["margen_duela"], x["margen_casa"], x["lado_bien"], x["total_duela"]), (2, 6.5, 1, 10))

    def test_aviso_de_jugador_en_dos_plantillas(self):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE plantillas(equipo TEXT, id TEXT, nombre TEXT, posicion TEXT)")
        db.executemany("INSERT INTO plantillas VALUES(?,?,?,'')",
                       [("BOS", "1", "Ana"), ("NY", "1", "Ana"), ("NY", "2", "Beto")])
        self.assertEqual(datos.en_dos_equipos(db), ["Ana aparece en dos plantillas (BOS y NY): revisa a mano."])

    def test_jugador_con_poca_muestra_no_se_descarta(self):
        proy, hist = liga()
        hist["BOS1"] = hist["BOS1"][-3:]
        for f in hist["BOS2"]:
            f["eq"] = "MIA"  # recién traspasado
        x = picks.partido(proy, hist, {}, "BOS", "NY", {}, 3, CFG, {})
        calidad = {j["jugador"]: j["calidad"] for j in x["jugadores"]}
        self.assertEqual((calidad["BOS 1"], calidad["BOS 2"]), ("C", "C"))

    def test_calendario_de_respaldo(self):
        equipo = lambda t, c, n: {"teamTricode": t, "teamCity": c, "teamName": n}
        p = datos.partido_cdn({"gameId": "1", "homeTeam": equipo("NYK", "New York", "Knicks"),
                               "awayTeam": equipo("SAS", "San Antonio", "Spurs")}, "2026-12-25T17:00:00Z")
        self.assertEqual((p["id"], p["local"], p["visita"], p["visita_nombre"]),
                         ("cdn-1", "NY", "SA", "San Antonio Spurs"))

    def test_historial_que_contradice_al_modelo(self):
        self.assertEqual(picks.con_historial([10] * 20, 15.5, "más", 0.8, CFG), (0, 20, True))
        self.assertFalse(picks.con_historial([20] * 16 + [10] * 4, 15.5, "más", 0.8, CFG)[2])

    def test_calibracion_con_bajas_y_rival(self):
        from herramientas.calibrar_picks import medir
        _, hist = liga()
        for j in ("BOS0",):
            hist[j] = hist[j][:20]  # deja de jugar: genera fechas con baja
        t = medir(hist, dict(CFG, simulaciones=300), cada=1)
        self.assertGreater(sum(c["casos"] for c in t["pts"].values()), 50)

    def test_calibrado_exige_casos_y_diferencia(self):
        cal = {"pts": {"80": {"casos": 199, "predicho": .85, "real": .85}}}
        self.assertFalse(picks.calibrada(cal, "pts", .85, CFG))
        cal["pts"]["80"]["casos"] = 200
        self.assertTrue(picks.calibrada(cal, "pts", .85, CFG))
        cal["pts"]["80"]["real"] = .80
        self.assertFalse(picks.calibrada(cal, "pts", .85, CFG))

    def test_tiros_de_la_caja(self):
        claves = ["fieldGoalsMade-fieldGoalsAttempted", "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                  "freeThrowsMade-freeThrowsAttempted"]
        caja = {"boxscore": {"players": [{"statistics": [{"keys": claves, "athletes": [
            {"athlete": {"id": 7}, "stats": ["8-17", "2-6", "3-4"]}]}]}]}}
        self.assertEqual(datos.leer_tiros(caja), [("7", 8, 17, 6, 3, 4)])





class Regresos(unittest.TestCase):
    """Alguien que faltó muchos partidos seguidos y vuelve (1-ene-2027: Duren y Reed)."""

    juegos = [("2026-11-%02d" % i, i) for i in range(1, 31)]

    def filas(self, ids, minutos=30):
        return [{"pid": i, "eq": "DET", "min": minutos} for i in ids]

    def test_detecta_al_que_vuelve_y_cuantos_lleva(self):
        hoy = picks.regreso(self.filas(range(1, 21)), self.juegos, "DET", "2026-09-01", picks.CFG)
        self.assertEqual((hoy["van"], hoy["normal"]), (0, 30.0))
        uno = picks.regreso(self.filas(list(range(1, 21)) + [30], 30), self.juegos, "DET", "2026-09-01", picks.CFG)
        self.assertEqual(uno["van"], 1)

    def test_no_marca_al_sano_al_suplente_ni_al_receso(self):
        sano = self.filas(range(1, 31))
        self.assertIsNone(picks.regreso(sano, self.juegos, "DET", "2026-09-01", picks.CFG))
        self.assertIsNone(picks.regreso(self.filas(range(1, 21), 12), self.juegos, "DET", "2026-09-01", picks.CFG))
        self.assertIsNone(picks.regreso(self.filas(range(1, 21)), self.juegos, "DET", "2026-12-01", picks.CFG))

    def test_sus_minutos_limitados_no_son_su_nuevo_rol(self):
        import numpy as np
        filas = [dict(f, pts=10, reb=5, ast=2, tri=0, fga=8, fta=2, fgm=4, tpa=0, ftm=2)
                 for f in self.filas(range(1, 21)) + self.filas(range(28, 31), 14)]
        cfg = dict(picks.CFG, prob_faltas=0)
        normal = picks.simular(filas, cfg, np.random.default_rng(1))["min"].mean()
        vuelve = picks.simular(filas, cfg, np.random.default_rng(1), regresa={"van": 0, "normal": 30})["min"].mean()
        self.assertLess(normal, 18)
        self.assertAlmostEqual(vuelve, 24, delta=1.5)


if __name__ == "__main__":
    unittest.main()
