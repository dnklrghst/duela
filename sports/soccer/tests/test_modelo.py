"""Partidos inventados para revisar el programa; no son resultados reales."""
import random
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from sports.soccer import evaluar as e
from sports.soccer import modelo as m

CONF = {"k": 0.03, "arrastre": 0.8, "peso_goles": 0.5, "pausa": 0.9, "rho": -0.05, "asc_ataque": -0.2,
        "asc_defensa": 0.15}
ELO = {"k": 12, "casa": 65, "arrastre": 0.8, "nuevo": -60, "goles": 0.1}


def liga_inventada():
    azar, salida = random.Random(3), []
    for temporada in (2021, 2022, 2023):
        equipos = ["A", "B", "C", "D", "E", "F" if temporada < 2023 else "G"]
        dia = date(temporada, 8, 1)
        for _ in range(4):
            for local in equipos:
                for visita in equipos:
                    if local != visita and azar.random() < 0.4:
                        dia += timedelta(days=1)
                        salida.append({"fecha": dia.isoformat(), "temporada": temporada, "local": local,
                                       "visita": visita, "goles_local": azar.randint(0, 3),
                                       "goles_visita": azar.randint(0, 2), "puerta_local": azar.randint(1, 8),
                                       "puerta_visita": azar.randint(1, 6), "momio_local": 2.0, "momio_empate": 3.4,
                                       "momio_visita": 3.8, "momio_over25": 1.9, "momio_under25": 1.9})
    return salida


class Modelo(unittest.TestCase):
    def test_no_ve_el_futuro_ni_el_mismo_dia(self):
        partidos = liga_inventada()
        corte = 60
        partidos[corte + 1]["fecha"] = partidos[corte]["fecha"]  # dos partidos el mismo día
        cambiados = [dict(p) for p in partidos]
        for p in cambiados[corte:]:
            p.update(goles_local=9, goles_visita=7, puerta_local=15, puerta_visita=12)
        antes, despues = e.probabilidades(partidos, {"modelo": CONF, "elo": ELO}), e.probabilidades(
            cambiados, {"modelo": CONF, "elo": ELO})
        for nombre in antes:
            self.assertEqual(antes[nombre][:corte + 2], despues[nombre][:corte + 2], nombre)
            self.assertNotEqual(antes[nombre][corte + 2:], despues[nombre][corte + 2:], nombre)

    def test_marcadores_y_mercados(self):
        x = m.matriz(1.6, 1.1, -0.08)
        self.assertAlmostEqual(sum(map(sum, x)), 1.0)
        self.assertGreater(x[0][0], m.matriz(1.6, 1.1)[0][0])  # rho negativo sube el 0-0
        r = m.mercados(x)
        for lado in ("total", "local", "visita"):
            valores = [r[lado][k] for k in sorted(r[lado])]
            self.assertEqual(valores, sorted(valores, reverse=True))
        self.assertAlmostEqual(sum(r["tres"]), 1.0)
        self.assertAlmostEqual(r["local"][0.5], 1 - sum(x[0]))

    def test_ascendido_arranca_mas_abajo(self):
        estado = m.Estado(CONF)
        estado.avanzar(2022, "2022-08-01")
        estado.actualizar({"fecha": "2022-08-01", "local": "A", "visita": "B", "goles_local": 1, "goles_visita": 1,
                           "puerta_local": None, "puerta_visita": None}, (1.5, 1.1))
        estado.avanzar(2023, "2023-08-01")
        self.assertEqual(estado.fuerza("Nuevo"), (-0.2, 0.15))
        self.assertFalse(estado.es_nuevo("A"))

    def test_sin_margen(self):
        self.assertAlmostEqual(sum(e.sin_margen(2.0, 3.4, 3.8)), 1.0)
        self.assertIsNone(e.sin_margen(2.0, None, 3.8))

    def test_ajuste_no_mira_el_examen(self):
        partidos = liga_inventada()
        cambiados = [dict(p, goles_local=6) if p["temporada"] > 2022 else p for p in partidos]
        self.assertEqual(e.ajustar_liga(partidos), e.ajustar_liga(cambiados))

    def test_examen_y_solo_activa_lo_que_gana(self):
        res = e.examinar_liga(liga_inventada(), {"modelo": CONF, "elo": ELO}, (2023,))
        self.assertEqual(set(res["mercados"]), set(e.MERCADOS))
        for f in res["mercados"].values():
            self.assertEqual(f["activo"], all(f[n]["ic90"][0] > 0 for n in e.REFERENCIAS))

    def test_sin_historial_avisa(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        dicho = []
        self.assertEqual(e.principal([], tmp, dicho.append), 1)
        self.assertIn("Cargar_SOCCER.cmd", dicho[0])


if __name__ == "__main__":
    unittest.main()
