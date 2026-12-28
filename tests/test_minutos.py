import unittest
from datetime import date, timedelta

import numpy as np

from herramientas import probar_minutos as pm
from sports.nba import picks


def inventado(baja_seguidas):
    """Dos equipos; en noches seguidas cada jugador juega `baja_seguidas` minutos menos."""
    rng = np.random.default_rng(3)
    hist, dia = {}, date(2025, 1, 1)
    for n in range(150):
        seguidas = n % 3 == 1
        dia += timedelta(days=1 if seguidas else 2)
        for eq, rival in (("A", "B"), ("B", "A")):
            for i in range(8):
                minutos = 30 - 2 * i - (baja_seguidas if seguidas else 0) + rng.normal(0, 1)
                hist.setdefault(eq + str(i), []).append(
                    {"dia": dia.isoformat(), "pid": n, "eq": eq, "rival": rival, "min": float(minutos), "fga": 8})
    return hist


class Minutos(unittest.TestCase):
    def test_encuentra_el_efecto_del_descanso(self):
        texto = "\n".join(pm.reporte(pm.casos(inventado(5), picks.CFG, {})))
        self.assertRegex(texto, r"Descanso +SIRVE")

    def test_sin_efecto_no_activa_nada(self):
        texto = "\n".join(pm.reporte(pm.casos(inventado(0), picks.CFG, {})))
        self.assertRegex(texto, r"Descanso +NO SIRVE")

    def test_no_mira_el_futuro(self):
        hist = inventado(0)
        antes = pm.casos(hist, picks.CFG, {})
        ultimo = max(f["dia"] for f in hist["A0"])
        for filas in hist.values():
            filas[-1]["min"] = 1.0
        despues = pm.casos(hist, picks.CFG, {})
        self.assertEqual([c[2] for c in antes if c[0] == ultimo], [c[2] for c in despues if c[0] == ultimo])


if __name__ == "__main__":
    unittest.main()
