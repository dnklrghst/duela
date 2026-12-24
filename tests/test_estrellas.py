import random
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sports.nba import modelo as m, proyeccion  # noqa: E402
from sports.nba.contexto import SEDES  # noqa: E402


class Calibracion(unittest.TestCase):
    def filas_sinteticas(self, k_estrella, k_resto, n=4000):
        rng = np.random.default_rng(7)
        filas = []
        for _ in range(n):
            me, mj = rng.normal(0, 5), rng.normal(0, 4)
            f = {"me": me, "mj": mj, "bl": 0.0, "bv": 0.0, "aus_l": [], "aus_v": []}
            z_s = z_r = 0.0
            for clave, signo in (("aus_l", -1.0), ("aus_v", 1.0)):
                if rng.random() < 0.25:                      # baja grande (estrella)
                    d = float(rng.uniform(3, 7))
                    f[clave].append((1, d))
                    z_s += signo * d
                if rng.random() < 0.4:                       # baja chica
                    d = float(rng.uniform(0.3, 1.5))
                    f[clave].append((2, d))
                    z_r += signo * d
            f["margen"] = me + mj + k_estrella * z_s + k_resto * z_r + float(rng.normal(0, 12))
            filas.append(f)
        return filas

    MEZCLA = {"margen": [1.0, 0.0, 0.0, 0.0, 1.0]}

    def test_detecta_que_las_estrellas_pesan_poco(self):
        r = m.calibrar_bajas(self.filas_sinteticas(0.8, 0.0), self.MEZCLA)
        self.assertGreater(r["estrella"]["k"], 0.4)
        self.assertGreater(r["estrella"]["ic90"][0], 0)           # el intervalo excluye al cero
        escala, _ = m.escala_sugerida(r["estrella"])
        self.assertGreater(escala, 1.4)

    def test_no_toca_lo_que_ya_esta_bien(self):
        r = m.calibrar_bajas(self.filas_sinteticas(0.0, 0.0), self.MEZCLA)
        self.assertEqual(m.escala_sugerida(r["estrella"])[0], 1.0)
        self.assertEqual(m.escala_sugerida(r["resto"])[0], 1.0)

    def test_detecta_que_pesan_de_mas(self):
        r = m.calibrar_bajas(self.filas_sinteticas(-0.5, 0.0), self.MEZCLA)
        self.assertLess(m.escala_sugerida(r["estrella"])[0], 0.8)

    def test_con_pocos_partidos_no_se_mueve(self):
        g = {"juegos": 10, "k": 2.0, "ic90": [1.0, 3.0]}
        self.assertEqual(m.escala_sugerida(g)[0], 1.0)

    @unittest.skip("el ajuste de estrellas no se aplicó")
    def test_factor_por_tamano(self):
        esc = {"estrella": 1.5, "resto": 1.0, "umbral": 2.0}
        self.assertEqual(proyeccion.factor_escala(3.0, esc), 1.5)
        self.assertEqual(proyeccion.factor_escala(1.0, esc), 1.0)


class Recorrido(unittest.TestCase):
    def test_registra_titulares_ausentes_con_su_valor(self):
        rnd = random.Random(3)
        equipos = sorted(SEDES)[:6]
        juegos, dia, n = [], date(2026, 11, 1), 0
        for _ in range(200):
            dia += timedelta(days=1)
            orden = equipos[:]
            rnd.shuffle(orden)
            for a, b in zip(orden[0::2], orden[1::2]):
                n += 1
                jug, pts = {}, {}
                for e in (a, b):
                    ide = equipos.index(e) * 100
                    juega_estrella = rnd.random() > 0.2
                    lista = {}
                    for k in range(8):
                        if k == 0 and not juega_estrella:
                            continue
                        lista[ide + k] = (36.0 if k == 0 else (30.0 if k < 5 else 15.0), "J%d" % (ide + k), 45.0 if k == 0 else 18.0)
                    jug[e] = lista
                    pts[e] = 108 + (8 if juega_estrella else 0) + rnd.gauss(0, 7)
                juegos.append({"id": str(n), "dia": dia, "temp": 2027, "local": a, "visita": b,
                               "pl": round(pts[a]), "pv": round(pts[b]), "jug": jug})
        p = {"vida_media": 45, "castigo_equipo": 2, "vida_media_jug": 365, "castigo_jugador": 30,
             "castigo_total": 30, "peso_produccion": 0.3}
        filas = m.recorrer(juegos, p, 2027)
        self.assertGreater(len(filas), 300)
        valores = [d for f in filas for clave in ("aus_l", "aus_v") for jid, d in f[clave] if jid % 100 == 0]
        self.assertGreater(len(valores), 30)                      # se registraron ausencias de la estrella
        self.assertGreater(sum(valores) / len(valores), 0)        # y el modelo les da valor positivo


class Falso(proyeccion.Proyector):
    """Liga de juguete: la estrella del local (id 1) vale 6 puntos de margen por cinco en cancha."""

    def __init__(self):
        self.plantillas = {"AAA": {i: "A%d" % i for i in range(1, 7)}, "BBB": {i: "B%d" % i for i in range(11, 17)}}

    def activos(self, t):
        return {j: 30.0 for j in self.plantillas[t]}

    def numeros(self, local, visita, rl, rv):
        f = lambda rep: sum(s * (6.0 if j == 1 else 0.0) for j, s in rep.items())  # noqa: E731
        return f(rl) - f(rv), 220.0


class Aplicacion(unittest.TestCase):
    def setUp(self):
        self.antes = proyeccion.PARAMETROS.get("escala_bajas")

    def tearDown(self):
        proyeccion.PARAMETROS["escala_bajas"] = self.antes

    def correr(self, esc):
        proyeccion.PARAMETROS["escala_bajas"] = esc
        return Falso().partido("AAA", "BBB", {"AAA": [{"jugador": "A1", "estado": "Out"}]})

    def test_sin_escala_el_margen_sigue_igual(self):
        r = self.correr({"estrella": 1.0, "resto": 1.0, "umbral": 2.0})
        self.assertAlmostEqual(r["margen"], 0.0, places=1)
        self.assertAlmostEqual(r["margen_sin_bajas"], 5.0, places=1)

    @unittest.skip("el ajuste de estrellas no se aplicó")
    def test_escala_de_estrellas_aumenta_el_peso_de_la_baja(self):
        base = self.correr({"estrella": 1.0, "resto": 1.0, "umbral": 2.0})
        mas = self.correr({"estrella": 2.0, "resto": 1.0, "umbral": 2.0})
        self.assertAlmostEqual(mas["margen"] - base["margen"], -5.0, places=1)
        self.assertAlmostEqual(mas["ausentes"]["AAA"][0]["puntos"], 2 * base["ausentes"]["AAA"][0]["puntos"], places=1)
        self.assertLess(mas["prob_local"], base["prob_local"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
