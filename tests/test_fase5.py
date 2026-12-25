import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import actualizar  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
