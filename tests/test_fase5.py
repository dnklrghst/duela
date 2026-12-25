import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import actualizar  # noqa: E402
from sports.nba import equipos, modelo, proyeccion  # noqa: E402
from test_cuartos import liga  # noqa: E402


class SepararPicks(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())

    def datos(self, estado="pre"):
        return {"jornada": "2026-12-25", "partidos": [
            {"visita": "SA", "local": "NY", "estado": estado, "picks": {"lista": [1]}},
            {"visita": "MIA", "local": "BOS", "estado": "pre", "picks": None}]}

    def test_cada_partido_en_su_archivo(self):
        d = self.datos()
        actualizar.separar_picks(self.t, d)
        ruta = self.t / "docs" / d["partidos"][0]["picks_archivo"]
        self.assertEqual(json.loads(ruta.read_text(encoding="utf-8")), {"lista": [1]})
        self.assertNotIn("picks", d["partidos"][0])
        self.assertNotIn("picks_archivo", d["partidos"][1])

    def test_borra_los_que_ya_no_se_usan(self):
        actualizar.separar_picks(self.t, self.datos())
        actualizar.separar_picks(self.t, {"jornada": "2026-12-26", "partidos": []})
        self.assertEqual(list((self.t / "docs" / "picks").glob("*.json")), [])

    def test_si_no_hay_partidos_nuevos_conserva_los_archivos(self):
        d = self.datos()
        actualizar.separar_picks(self.t, d)
        actualizar.separar_picks(self.t, d)  # así llega el último dato bueno
        self.assertTrue((self.t / "docs" / d["partidos"][0]["picks_archivo"]).exists())


class Equipos(unittest.TestCase):
    def test_estadisticas_y_lugar(self):
        db, dia = liga(Path(tempfile.mkdtemp()), 0.0)
        t = equipos.estadisticas(db, 2026, dia)
        x = t["BOS"]
        self.assertEqual(x["partidos"], x["ganados"] + x["perdidos"])
        self.assertEqual(len(x["ultimos"]), 5)
        self.assertEqual(sorted(e["lugar"]["pts"] for e in t.values()), list(range(1, 31)))
        mejor = min(t, key=lambda e: t[e]["lugar"]["contra"])
        self.assertEqual(t[mejor]["contra"], min(e["contra"] for e in t.values()))
        self.assertEqual(equipos.estadisticas(db, 2030, dia), {})


class Simulador(unittest.TestCase):
    def test_quitar_un_jugador_da_lo_mismo_que_el_modelo(self):
        db, dia = liga(Path(tempfile.mkdtemp()), 0.0)
        pr = proyeccion.Proyector(db, dia)
        r = pr.partido("BOS", "NY", {})
        fuera = r["sim"]["eq"]["BOS"][0][0]
        real = pr.partido("BOS", "NY", {"BOS": [{"jugador": fuera, "estado": "Out"}]})
        s = r["sim"]

        def valores(e, sin=None):  # la misma cuenta que hace la página
            minutos = {n: m * (0 if n == sin else p) for n, m, _, _, p, _ in s["eq"][e]}
            rep = modelo.reparto({n: v for n, v in minutos.items() if v > 0})
            return [sum(rep.get(j[0], 0) * j[i] for j in s["eq"][e]) for i in (2, 3)]

        a, b = valores("BOS"), valores("BOS", fuera)
        self.assertAlmostEqual(s["m"] + s["cm"] * (b[0] - a[0]), real["margen"], delta=0.11)
        self.assertAlmostEqual(s["t"] + s["ct"] * (b[1] - a[1]), real["total"], delta=0.11)


class Anotadores(unittest.TestCase):
    def test_faltar_un_anotador_baja_los_puntos_de_su_equipo(self):
        margen, total = proyeccion.corregir(0, 220, 1, 0)
        local, visita = (total + margen) / 2, (total - margen) / 2
        self.assertAlmostEqual(local, 110 - 1.12)
        self.assertAlmostEqual(visita, 110 + 0.93 - 1.12)

    def test_solo_cuenta_quien_anota_y_juega_mucho(self):
        db, dia = liga(Path(tempfile.mkdtemp()), 0.0)
        pr = proyeccion.Proyector(db, dia)
        jid = next(iter(pr.activos("BOS")))
        db.execute("UPDATE jugadores SET pts=30, min=34 WHERE id=?", (jid,))
        self.assertIn(jid, proyeccion.anotadores(db, pr.hist, dia))
        db.execute("UPDATE jugadores SET pts=8 WHERE id=?", (jid,))
        self.assertNotIn(jid, proyeccion.anotadores(db, pr.hist, dia))


if __name__ == "__main__":
    unittest.main()
