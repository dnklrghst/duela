import json
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from sports.nhl import evaluar_jugadores as ej, historial, proyecciones as pr

PAR = json.loads(ej.PARAMETROS.read_text(encoding="utf-8"))


def temporada(dias=40, season=2025):
    """AAA y BBB se enfrentan; a1 tira 4 veces y b1 una, siempre."""
    salida = []
    for d in range(dias):
        fecha = (date(season - 1, 10, 1) + timedelta(days=2 * d)).isoformat()
        g, casa = "%d-%d" % (season, d), ("AAA", "BBB")[d % 2]
        patinadores = []
        for equipo, rival, tiros in (("AAA", "BBB", 4), ("BBB", "AAA", 1)):
            for i in (1, 2):
                x = (i == 1 and d % 2, 1, tiros, 2, 1, 0, 2)
                patinadores.append((g, equipo[0].lower() + str(i), "J. " + equipo, equipo, rival,
                                    int(equipo == casa), "F" if i == 1 else "D", 1200 if i == 1 else 900,
                                    tuple(int(v) for v in x), casa))
        porteros = [(g, "gAAA", "G. A", "AAA", "BBB", int(casa == "AAA"), 1, 20, 19),
                    (g, "gBBB", "G. B", "BBB", "AAA", int(casa == "BBB"), 1, 40, 36)]
        salida.append((fecha, season, patinadores, porteros))
    return salida


class Proyecciones(unittest.TestCase):
    def setUp(self):
        self.dias = temporada()
        self.estado = pr.estado_actual(self.dias, PAR)

    def proyectar(self, pid="a1", rival="BBB"):
        j = self.estado.jugadores[pid]
        return pr.patinador(self.estado.componentes(j, rival, True, "AAA", PAR["alfa_toi"]), PAR["stats"])

    def test_el_que_mas_tira_sale_arriba(self):
        a, b = self.proyectar("a1"), self.proyectar("b1", "AAA")
        self.assertGreater(a["tiros"], 2 * b["tiros"])
        self.assertAlmostEqual(a["minutos"], 20)
        self.assertAlmostEqual(a["puntos"], a["goles"] + a["asistencias"])

    def test_atajadas_segun_quien_tira(self):
        muchas = pr.atajadas(self.estado.portero("gBBB", "BBB", "AAA", True), PAR["atajadas"])
        pocas = pr.atajadas(self.estado.portero("gAAA", "AAA", "BBB", True), PAR["atajadas"])
        self.assertGreater(muchas, pocas)

    def test_no_mira_el_futuro_ni_el_mismo_dia(self):
        cambiados = self.dias[:20] + [(f, s, [p[:8] + ((9,) * 7,) + p[9:] for p in pat], por)
                                      for f, s, pat, por in self.dias[20:]]
        def visto(dias):
            filas = {}
            ej.recorrer(dias, pr.Estado(PAR["decae"], (PAR["alfa_toi"],)), {2025},
                        lambda e, f, j, x, a: filas.setdefault(
                            (f, x[1]), e.componentes(j, x[4], x[5], x[9], a)),
                        lambda *a: None, PAR["alfa_toi"])
            return filas
        antes, despues = visto(self.dias), visto(cambiados)
        for clave in antes:
            if clave[0] <= self.dias[20][0]:
                self.assertEqual(antes[clave], despues[clave])

    def test_no_opina_con_pocos_partidos(self):
        casos = []
        ej.recorrer(temporada(pr.MIN_PREVIOS), pr.Estado(), {2025},
                    lambda *a: casos.append(1), lambda *a: casos.append(1), 0.15)
        self.assertEqual(casos, [])

    def test_partido_por_jugarse_quita_al_que_no_juega(self):
        todos = pr.de_equipo(self.estado, PAR, "AAA", "BBB", True, "AAA")
        self.assertEqual([x["id"] for x in todos], ["a1", "a2"])
        self.assertEqual(todos[0]["reciente"]["tiros"], 4)
        sin = pr.de_equipo(self.estado, PAR, "AAA", "BBB", True, "AAA", fuera={"a1"})
        self.assertEqual([x["id"] for x in sin], ["a2"])


class Examen(unittest.TestCase):
    def test_examen_control_e_informe(self):
        dias = temporada()
        res = ej.examinar(dias, PAR, range(2025, 2026))
        self.assertEqual(set(res), set(PAR["usar"]))
        self.assertIn("atajadas", ej.informe(res, "Prueba", PAR["usar"]))
        self.assertIn("power play", ej.informe_control(ej.control(dias, PAR, range(2025, 2026))))

    def test_activa_solo_si_gana_a_las_dos(self):
        self.assertTrue(ej.gana({"ic_reciente": [0.1, 1], "ic_largo": [0.1, 1]}))
        self.assertFalse(ej.gana({"ic_reciente": [0.1, 1], "ic_largo": [-0.1, 1]}))

    def test_carga_desde_la_base(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        db = historial.abrir(tmp)
        db.execute("INSERT INTO partidos(game_id,local,estado) VALUES('1','AAA','final')")
        db.execute("INSERT INTO patinadores VALUES('1',2025,'2024-10-01','a1','J. A','AAA','BBB',1,'C',900,"
                   "1,0,1,3,2,0,1,0,0,0,0,0)")
        db.execute("INSERT INTO porteros VALUES('1',2025,'2024-10-01','g','G. A','AAA','BBB',1,1,3600,30,28,2,'W')")
        (fecha, season, pat, por), = pr.cargar(db)
        db.close()
        self.assertEqual(pat[0][8], (1, 0, 3, 2, 0, 1, 0))  # goles, asist, tiros, hits, bloqueos, gol PP, castigo
        self.assertEqual((por[0][7], por[0][8]), (30, 28))


if __name__ == "__main__":
    unittest.main()
