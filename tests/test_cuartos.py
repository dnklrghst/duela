import random
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "herramientas"))
import calibrar_cuartos as cal  # noqa: E402
from sports.nba import cuartos, datos, proyeccion  # noqa: E402
from sports.nba.contexto import SEDES  # noqa: E402

cal.decir = lambda t="": None
EQUIPOS = sorted(SEDES)


def liga(carpeta, efecto, dias=260, semilla=5):
    """Liga inventada en una base real. `efecto` = puntos que un equipo mueve del 3C al 1C (o al revés)."""
    rnd = random.Random(semilla)
    db = datos.abrir(carpeta)
    patron = {e: efecto * (1 if i % 2 else -1) for i, e in enumerate(EQUIPOS)}
    for i, e in enumerate(EQUIPOS):
        db.executemany("INSERT INTO plantillas VALUES(?,?,?,'G')", [(e, "%d" % (i * 100 + k), "J%d" % (i * 100 + k))
                                                                     for k in range(9)])
    dia, n = date(2024, 10, 22), 0
    for d in range(dias):
        dia += timedelta(days=2 if d != dias // 2 else 120)
        temp = 2025 if d < dias // 2 else 2026
        orden = EQUIPOS[:]
        rnd.shuffle(orden)
        for loc, vis in zip(orden[0::2], orden[1::2]):
            n += 1
            q = []
            for eq, base in ((loc, 28.5), (vis, 27.5)):
                q.append([round(base + rnd.gauss(0, 5) + (patron[eq] if c == 0 else -patron[eq] if c == 2 else 0))
                          for c in range(4)])
            if sum(q[0]) == sum(q[1]):
                q[0].append(12)
                q[1].append(9)
            db.execute("INSERT INTO partidos(id,dia,temporada,tipo,local,visita,pts_local,pts_visita,cuartos_local,"
                       "cuartos_visita,estado,caja,detalle) VALUES(?,?,?,2,?,?,?,?,?,?,'final',1,1)",
                       (str(n), dia.isoformat(), temp, loc, vis, sum(q[0]), sum(q[1]),
                        ",".join(map(str, q[0])), ",".join(map(str, q[1]))))
            for eq, cq in ((loc, q[0]), (vis, q[1])):
                base_id = EQUIPOS.index(eq) * 100
                for c in range(4):
                    db.execute("INSERT INTO periodos VALUES(?,?,?,?,?,?,?,?)", (str(n), eq, c + 1, cq[c], 22, 5, 3, 2))
                for k in range(9):
                    por_cuarto = [600 if k < 5 else 225] * 4
                    mins = sum(por_cuarto) / 60
                    db.execute("INSERT INTO jugadores VALUES(?,?,?,?,?,?,?,?,?,?)",
                               (str(n), eq, str(base_id + k), "J%d" % (base_id + k), k < 5, mins, sum(cq) // 9, 4, 3, 1))
                    db.executemany("INSERT INTO minutos VALUES(?,?,?,?)",
                                   [(str(n), str(base_id + k), c + 1, s) for c, s in enumerate(por_cuarto)])
    db.commit()
    return db, dia + timedelta(days=2)


class Cuartos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db, cls.dia = liga(Path(tempfile.mkdtemp()), 2.5)
        cls.p = cal.calibrar(cls.db)

    def test_detecta_un_efecto_real_por_equipo(self):
        self.assertIn(self.p["modo"], ("equipo", "ritmo"))

    def test_sin_efecto_real_se_queda_con_la_liga(self):
        db, _ = liga(Path(tempfile.mkdtemp()), 0.0)
        self.assertEqual(cal.calibrar(db)["modo"], "liga")

    def test_los_cuartos_y_la_prorroga_suman_el_marcador(self):
        for p in (self.p, dict(cuartos.BASE, sin_calibrar=True)):
            c = cuartos.Cuartos(self.db, self.dia, p)
            t = c.tramos("BOS", "NY", 114.3, 108.9, 0.0, {"100": 1.0}, {"200": 1.0}, {})
            for lado, final in (("local", 114.3), ("visita", 108.9)):
                suma = sum(x[lado] for x in t["cuartos"]) + t["prorroga"][lado]
                self.assertAlmostEqual(suma, final, places=6)
                self.assertAlmostEqual(sum(x[lado] for x in t["mitades"]),
                                       sum(x[lado] for x in t["cuartos"]), places=6)
            for x in t["cuartos"] + t["mitades"]:
                self.assertEqual(x["gana_local"] + x["gana_visita"] + x["empate"], 100)
                self.assertAlmostEqual(x["total"], x["local"] + x["visita"], places=6)

    def test_dos_equipos_distintos_no_salen_iguales(self):
        c = cuartos.Cuartos(self.db, self.dia, self.p)
        par = lambda a, b: [x["local"] for x in c.tramos(a, b, 112, 110, 0, {}, {}, {})["cuartos"]]  # noqa: E731
        self.assertNotEqual(par(EQUIPOS[0], EQUIPOS[2]), par(EQUIPOS[1], EQUIPOS[3]))

    def test_no_usa_partidos_de_ese_dia_o_despues(self):
        temprano = cuartos.Cuartos(self.db, date(2025, 3, 1), self.p)
        self.assertLess(temprano.estado.n, cuartos.Cuartos(self.db, self.dia, self.p).estado.n)

    def test_historial_por_cuarto(self):
        h = cuartos.Cuartos(self.db, self.dia, self.p).historial("BOS")
        self.assertEqual((len(h["dif"]), len(h["ritmo"])), (4, 4))
        self.assertGreater(h["partidos"], 50)

    def test_entra_en_la_proyeccion_del_partido(self):
        r = proyeccion.Proyector(self.db, self.dia).partido("BOS", "NY", {})
        self.assertEqual(len(r["tramos"]["cuartos"]), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
