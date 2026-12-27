import json
import unittest
from datetime import date, timedelta

from sports.soccer import jugadores as j, probabilidad_jugadores as p


def fila(dia, pid, tiros=2, amarillas=0, rojas=0, titular=1):
    x = dict.fromkeys(j.STATS + ("recibidas",), 0)
    x.update(liga="ENG1", fecha=str(date(2026, 8, 1) + timedelta(7 * dia)), local="A", visita="B", equipo="A",
             player_id=pid, nombre=pid, posicion="F", titular=titular, minutos=90, tiros=tiros,
             amarillas=amarillas, rojas=rojas)
    return x


def parametros(calibrado=True, activo=True):
    forma = {"tipo": "poisson", "factor": 1.0}
    bandas = [{"desde": d, "calibrado": calibrado} for d in p.CORTES[:-1]]
    return {"dist": {"sin": {"tiros": forma}}, "usar": {"sin": {"tiros 1.5": activo}},
            "bandas": {"sin": {"tiros 1.5": bandas}}}


class Probabilidades(unittest.TestCase):
    def test_solo_da_porcentaje_si_esta_activo_y_calibrado(self):
        mas, empate, estado = p.probabilidad(parametros(), "sin", "tiros", 2.0, 1.5)
        self.assertEqual(estado, "calibrada")
        self.assertAlmostEqual(mas, 0.594, places=3)
        self.assertEqual(empate, 0.0)
        self.assertEqual(p.probabilidad(parametros(calibrado=False), "sin", "tiros", 2.0, 1.5),
                         (None, None, "sin calibrar"))
        self.assertEqual(p.probabilidad(parametros(activo=False), "sin", "tiros", 2.0, 1.5), (None, None, "apagado"))
        self.assertEqual(p.probabilidad(parametros(), "sin", "tiros", 2.0, 4.5)[2], "sin calibrar")  # sin examen
        self.assertEqual(p.probabilidad(parametros(), "sin", "tiros", 2.0, 1.5, pj=p.MIN_PJ - 1)[2], "sin calibrar")

    def test_calibracion_exige_casos_y_error_chico(self):
        self.assertTrue(p.cumple(200, 0.50, 0.52))
        self.assertFalse(p.cumple(199, 0.50, 0.50))
        self.assertFalse(p.cumple(5000, 0.50, 0.54))
        self.assertFalse(p.cumple(5000, 0.05, 0.07))   # 2 puntos, pero 40% de error

    def test_bandas(self):
        self.assertEqual([p.CORTES[p.indice_banda(x)] for x in (0.0, 0.049, 0.05, 0.299, 0.95, 1.0)],
                         [0.0, 0.0, 0.05, 0.2, 0.9, 0.9])

    def test_cada_fecha_usa_solo_lo_anterior(self):
        filas = [fila(d, str(i), tiros=(d + i) % 4) for d in range(8) for i in range(5)]
        proy = {"tiros": {"peso": 0.9, "k": 4, "rival": 0.5}}
        antes = p.recoger([dict(f) for f in filas], proy, desde_refs="2026-01-01")["tiros"]
        cambiadas = [dict(f, tiros=50) if f["fecha"] == filas[-1]["fecha"] else dict(f) for f in filas]
        despues = p.recoger(cambiadas, proy, desde_refs="2026-01-01")["tiros"]
        self.assertEqual([(c["sin"], c["con"], c["refs"]) for c in antes],
                         [(c["sin"], c["con"], c["refs"]) for c in despues])

    def test_tarjeta_y_gol_o_asistencia(self):
        x = p.completar([dict(fila(0, "a", amarillas=1, rojas=1), goles=1, asistencias=2)])[0]
        self.assertEqual((x["tarjeta"], x["gol_asis"]), (2, 3))

    def test_ajustes_guardados_completos(self):
        par = json.loads(p.PARAMETROS.read_text(encoding="utf-8"))
        mercados = {p.nombre(s, l) for s in p.STATS for l in p.LINEAS[s]}
        for modo in p.MODOS:
            self.assertEqual(set(par["usar"][modo]), mercados)
            self.assertEqual(set(par["bandas"][modo]), mercados)


if __name__ == "__main__":
    unittest.main()
