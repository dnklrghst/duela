"""Partidos inventados para revisar el programa; no son resultados reales."""
import json
import random
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from sports.soccer import esquinas as q
from sports.soccer import evaluar_esquinas as e
from sports.soccer import historial
from sports.soccer.ligas import LIGAS

CONF = {"k": 0.005, "arrastre": 0.8, "peso_esquinas": 0.6, "pausa": 0.9, "favorito": 0.3, "liga_n": 600,
        "asc_ataque": 0.0, "asc_defensa": 0.0}


def inventados(temporadas=(2019, 2020, 2021), jornadas=3):
    azar, salida = random.Random(5), []
    equipos = list("ABCDEFGH")
    for t in temporadas:
        dia = date(t, 8, 1)
        for _ in range(jornadas):
            for local in equipos:
                for visita in equipos:
                    if local != visita:
                        dia += timedelta(days=1)
                        extra = 3 if local == "A" else 0
                        salida.append({"fecha": dia.isoformat(), "temporada": t, "local": local, "visita": visita,
                                       "esquinas_local": azar.randint(2, 8) + extra,
                                       "esquinas_visita": azar.randint(1, 7), "tiros_local": azar.randint(6, 18),
                                       "tiros_visita": azar.randint(4, 15), "ventaja": 0.0})
    return salida


class Esquinas(unittest.TestCase):
    def test_no_ve_el_futuro_ni_el_mismo_dia(self):
        partidos = inventados()
        corte = 100
        partidos[corte + 1]["fecha"] = partidos[corte]["fecha"]
        cambiados = [dict(p) for p in partidos]
        for p in cambiados[corte:]:
            p.update(esquinas_local=20, esquinas_visita=18)
        antes, despues = q.recorrer(partidos, CONF)[0], q.recorrer(cambiados, CONF)[0]
        self.assertEqual(antes[:corte + 2], despues[:corte + 2])
        self.assertNotEqual(antes[corte + 2:], despues[corte + 2:])
        ra, rd = q.referencias(partidos), q.referencias(cambiados)
        self.assertEqual(ra[:corte + 2], rd[:corte + 2])

    def test_distribucion_y_lineas(self):
        for r in (None, 12):
            d = q.distribucion(5.0, r)
            self.assertAlmostEqual(sum(d), 1.0)
            self.assertAlmostEqual(sum(k * v for k, v in enumerate(d)), 5.0, places=2)
            mas, igual, menos = q.linea(d, 5)
            self.assertAlmostEqual(mas + igual + menos, 1.0)
            self.assertGreater(igual, 0)
            self.assertEqual(q.linea(d, 4.5)[1], 0)

    def test_favorito_y_equipo_que_saca_mas(self):
        _, estado = q.recorrer(inventados(), CONF)
        self.assertGreater(estado.esperados("A", "B")[0], estado.esperados("C", "B")[0])
        self.assertGreater(estado.esperados("C", "B", 0.5)[0], estado.esperados("C", "B")[0])
        self.assertLess(estado.esperados("C", "B", 0.5)[1], estado.esperados("C", "B")[1])

    def test_poca_historia_no_se_ajusta_ni_se_activa(self):
        pocos = inventados((2022,), 1)
        self.assertIsNone(e.ajustar_liga(pocos))
        par = {"modelo": CONF, "equipo_n": 19, "r_equipo": 12, "r_total": 70, "r_liga": [12, 70],
               "r_ref_equipo": [12, 70]}
        res = e.examinar_liga(pocos, par, (2022,))
        self.assertFalse(any(f["activo"] for f in res["mercados"].values()))

    def test_programa_completo(self):
        raiz = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, raiz, True)
        db = historial.abrir(raiz)
        goles = {"k": 0.02, "arrastre": 0.8, "peso_goles": 1.0, "pausa": 1.0, "rho": 0.0}
        columnas = ("fecha", "temporada", "local", "visita", "esquinas_local", "esquinas_visita", "tiros_local",
                    "tiros_visita")
        with db:
            for liga in ("ENG1", "MX"):
                temporadas = (2019, 2020, 2021, 2022, 2023) if liga == "ENG1" else (2023,)
                for p in inventados(temporadas):
                    db.execute("INSERT INTO partidos(liga,%s,goles_local,goles_visita,prioridad,fuentes) "
                               "VALUES(%s)" % (",".join(columnas), ",".join("?" * 13)),
                               [liga] + [p[c] for c in columnas] + [1, 1, 1, "prueba"])
        db.close()
        destino = raiz / "p.json"
        conf = {k: {"modelo": goles} for k in LIGAS}
        rejillas = e.REJILLA
        e.REJILLA = {"k": (0.005, 0.01)}
        self.addCleanup(setattr, e, "REJILLA", rejillas)
        self.assertEqual(e.principal(["--ajustar"], raiz, lambda t: None, destino, conf), 0)
        guardado = json.loads(destino.read_text(encoding="utf-8"))
        self.assertTrue(guardado["ligas"]["MX"]["prestado"])
        self.assertEqual(guardado["activos"]["MX"], [])
        self.assertEqual(e.principal([], raiz, lambda t: None, destino, conf), 0)
        self.assertTrue((raiz / "datos" / "soccer_examen_esquinas.txt").exists())
        db = historial.abrir(raiz)
        r = q.pronosticar(db, "ENG1", "A", "B", "2024-08-01", guardado["ligas"]["ENG1"], goles)
        db.close()
        self.assertGreater(r["local"], r["visita"])
        self.assertAlmostEqual(sum(r["dist_total"]), 1.0)


if __name__ == "__main__":
    unittest.main()
