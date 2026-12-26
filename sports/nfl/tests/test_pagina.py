import datetime as dt
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from core import publicar, util
from sports.nfl import lineas, pagina, probabilidades as pr

PAR = json.loads(pr.PARAMETROS.read_text(encoding="utf-8"))
AHORA = dt.datetime(2026, 12, 26, 13, tzinfo=dt.timezone.utc)
JUEGO = {"id": "9", "local": "SEA", "visita": "LAR", "inicio": dt.datetime(2026, 12, 27, 18, tzinfo=dt.timezone.utc),
         "margen": 3.2, "total_duela": 45.4, "qb": {"local": "Sam Bueno"}, "notas": ["Sin lista de lesionados de LAR."],
         "linea": {"spread_local": -3.0, "total": 44.0, "visto": "2026-12-26T12:00:00+00:00"}}
CASOS = [(a, li, m) for a, ls in (("local", (-7, -3, 0, 2.5)), ("visita", (-3.5, 0, 3, 7)),
                                  ("mas", (37.5, 44, 51)), ("menos", (37.5, 44, 51)))
         for li in ls for m in (1.3, 1.91, 2.04, 2.6, 5.0)]
SCRIPT = Path(__file__).resolve().parents[3] / "docs" / "nfl.js"


class Pagina(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def generar(self, juegos, avisos=()):
        pagina.generar(self.tmp, AHORA, lambda *a: (juegos, list(avisos)))
        return util.leer_json(self.tmp / "docs" / "nfl.json")

    def test_archivo_completo_y_sin_nombres_de_casas(self):
        d = self.generar([JUEGO, {**JUEGO, "id": "10", "linea": None}])
        j = d["partidos"][0]
        self.assertEqual((j["local"], j["duela"]["total"], j["escalera"]["base"]), ("SEA", 45.4, "linea"))
        self.assertEqual(sorted(j["dist"]), ["duela", "linea"])
        self.assertEqual(sorted(d["partidos"][1]["dist"]), ["duela"])
        self.assertAlmostEqual(sum(j["dist"]["linea"]["margen"]), 1, 3)
        self.assertEqual(sorted(j["linea"]), ["spread_local", "total", "visto"])  # sin origen de la línea
        self.assertNotIn("casa", json.dumps(d).lower())

    def test_aviso_para_la_pagina(self):
        d = self.generar([], ["Corre Cargar_NFL.cmd y vuelve a abrir esto."])
        self.assertEqual(d["partidos"], [])
        self.assertIn("Actualizar.cmd", d["avisos"][0])

    def test_si_falla_se_queda_el_archivo_anterior(self):
        ruta = self.tmp / "docs" / "nfl.json"
        util.guardar_json(ruta, {"generado": "antes"})

        def rompe(*a):
            raise RuntimeError("se rompió")
        with self.assertRaises(RuntimeError):
            pagina.generar(self.tmp, AHORA, rompe)
        self.assertEqual(util.leer_json(ruta), {"generado": "antes"})

    @unittest.skipUnless(shutil.which("node"), "sin Node: no se compara la página con Python")
    def test_la_pagina_da_las_mismas_cuentas(self):
        d = self.generar([JUEGO, {**JUEGO, "id": "10", "linea": None}])
        codigo = ("const n=require(process.argv[1]),x=JSON.parse(require('fs').readFileSync(0));"
                  "console.log(JSON.stringify(x.d.partidos.map(j=>x.casos.map(([a,l,m])=>{"
                  "const c=n.cuentas(j,x.d,a,l,m);return[c.duela.g,c.duela.e,n.veredicto(c,m,x.d.colchon)[1]]}))))")
        sale = subprocess.run(["node", "-e", codigo, str(SCRIPT)], input=json.dumps({"d": d, "casos": CASOS}),
                              capture_output=True, text=True, encoding="utf-8", check=True)
        for juego, filas in zip([JUEGO, {**JUEGO, "linea": None}], json.loads(sale.stdout)):
            for (apuesta, linea, momio), (gana, empate, texto) in zip(CASOS, filas):
                c = lineas.cuentas(juego, PAR["prob"], apuesta, linea, momio)
                self.assertAlmostEqual(gana, c["duela"][0], 3)
                self.assertAlmostEqual(empate, c["duela"][2], 3)
                self.assertEqual(texto, lineas.veredicto(c, momio), (apuesta, linea, momio))


@unittest.skipUnless(shutil.which("git"), "sin Git")
class DosCopias(unittest.TestCase):
    def test_conflicto_en_nfl_json_no_detiene_la_publicacion(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)

        def git(carpeta, *args):
            r = publicar.git(list(args), carpeta)
            self.assertEqual(r.returncode, 0, r.stderr)

        git(tmp, "init", "--bare", "remoto.git")
        copias = []
        for nombre in ("a", "b"):
            c = tmp / nombre
            (c / "docs").mkdir(parents=True)
            git(c, "init")
            for llave, valor in (("user.name", "prueba"), ("user.email", "p@p"), ("core.autocrlf", "false")):
                git(c, "config", llave, valor)
            git(c, "remote", "add", "origin", str(tmp / "remoto.git"))
            copias.append(c)
        a, b = copias
        (a / "docs" / "nfl.json").write_text("1", encoding="utf-8")
        publicar.publicar(a, "uno", hablar=lambda *x: None)
        git(b, "symbolic-ref", "HEAD", "refs/heads/main")
        git(b, "pull", "origin", "main")
        for c, texto in ((a, "2"), (b, "3")):
            (c / "docs" / "nfl.json").write_text(texto, encoding="utf-8")
            publicar.publicar(c, texto, hablar=lambda *x: None)
        self.assertEqual((b / "docs" / "nfl.json").read_text(encoding="utf-8"), "3")


if __name__ == "__main__":
    unittest.main()
