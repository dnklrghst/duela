import datetime as dt
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from sports.nfl import recolector as r, ventaja

UTC = dt.timezone.utc
INICIO = dt.datetime(2026, 12, 27, 18, tzinfo=UTC)
ANTES = INICIO - dt.timedelta(days=2)
CERCA = INICIO - dt.timedelta(hours=1)
JUEGO = {"id": "1", "inicio": INICIO, "local": "SEA", "visita": "LAR", "margen": 7.0, "total_duela": 48.0,
         "qb": {"local": "Sam"}, "notas": []}


class Ventaja(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.db = ventaja.abrir(self.tmp)
        self.addCleanup(self.db.close)

    def revisar(self, cuando, spread, total, estado="pre", puntos=(None, None)):
        """Como el recolector: guarda el partido y, si no ha empezado, su línea."""
        p = {"id": "1", "temporada": 2026, "tipo": "REG", "semana": 16, "inicio": "2026-12-27T18:00Z",
             "local": "SEA", "visita": "LAR", "estado": estado, "pts_local": puntos[0], "pts_visita": puntos[1]}
        linea = {c: None for c in r.CAMPOS}
        linea.update(casa="x", spread_local=spread, total=total, crudo="{}")
        r.guardar(self.db, [(p, linea)], "ESPN", cuando)

    def final(self, local, visita):
        self.revisar(INICIO + dt.timedelta(hours=4), None, None, "final", (local, visita))

    def cuantas(self):
        return self.db.execute("SELECT COUNT(*) FROM fotos").fetchone()[0]

    def test_solo_antes_de_empezar_y_si_algo_cambio(self):
        self.revisar(ANTES, -3.0, 44.0)
        self.assertEqual(ventaja.guardar(self.db, [JUEGO], [], ANTES), 1)
        self.assertEqual(ventaja.guardar(self.db, [JUEGO], [], CERCA), 0)
        self.assertEqual(ventaja.guardar(self.db, [{**JUEGO, "margen": 1.0}], [], INICIO), 0)
        self.assertEqual(self.cuantas(), 1)

    def test_las_fotos_no_se_modifican_ni_borran(self):
        self.revisar(ANTES, -3.0, 44.0)
        ventaja.guardar(self.db, [JUEGO], [], ANTES)
        for orden in ("DELETE FROM fotos", "UPDATE fotos SET datos='x'"):
            with self.assertRaises(sqlite3.DatabaseError):
                self.db.execute(orden)

    def test_califica_contra_la_primera_linea_y_mide_el_movimiento(self):
        self.revisar(ANTES, -3.0, 44.0)
        ventaja.guardar(self.db, [JUEGO], [], ANTES)      # Duela: local por 7 y 48 puntos
        self.revisar(CERCA, -4.5, 43.0)                   # spread a favor de Duela, total en contra
        ventaja.guardar(self.db, [JUEGO], [], CERCA)
        self.final(24, 20)                                # gana por 4: cubre -3, total 44 empata
        m = ventaja.medir(self.db)
        self.assertEqual((m["terminados"], m["sin_cierre"]), (1, 0))
        self.assertEqual(m["movimiento"], {"hacia": 1, "contra": 1, "igual": 0})
        self.assertEqual([(s["mercado"], s["ganadas"], s["n"], s["estado"]) for s in m["situaciones"]],
                         [("Spread", 1, 1, "en sombra"), ("Spread", 1, 1, "en sombra")])
        self.assertEqual((m["ultimos"][0]["spread"], m["ultimos"][0]["total"]), ("acertó", "empate"))
        self.assertEqual(m["ganador"], {"n": 1, "duela": 1, "linea": 1})

    def test_sin_revisar_cerca_no_hay_cierre(self):
        self.revisar(ANTES, -3.0, 44.0)
        ventaja.guardar(self.db, [JUEGO], [], ANTES)
        self.final(10, 20)
        m = ventaja.medir(self.db)
        self.assertEqual((m["sin_cierre"], sum(m["movimiento"].values())), (1, 0))
        self.assertEqual(m["ultimos"][0]["spread"], "falló")

    def test_historial_atrasado_no_cuenta(self):
        self.revisar(ANTES, -3.0, 44.0)
        ventaja.guardar(self.db, [JUEGO], ["Al historial le faltan partidos recientes."], ANTES)
        self.final(24, 20)
        m = ventaja.medir(self.db)
        self.assertEqual((m["terminados"], m["sin_contar"], m["situaciones"]), (0, 1, []))

    def test_la_compuerta_exige_muestra_y_resultado_fuera_de_ella(self):
        self.assertEqual(ventaja.compuerta([1] * 199), "en sombra")
        self.assertEqual(ventaja.compuerta([1, 0] * 150), "no pasa")
        self.assertEqual(ventaja.compuerta([1] * 150 + [1, 0] * 75), "no pasa")
        self.assertEqual(ventaja.compuerta([1, 1, 1, 0] * 75), "validada")

    def test_el_aviso_de_atraso_sigue_igual_en_vivo(self):
        self.assertIn('"' + ventaja.ATRASADO, (Path(ventaja.__file__).parent / "vivo.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
