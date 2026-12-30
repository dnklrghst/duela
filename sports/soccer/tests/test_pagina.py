import json
import shutil
import subprocess
import unittest
from pathlib import Path

from sports.soccer import esquinas as q, pagina

JS = Path(__file__).resolve().parents[3] / "docs" / "soccer.js"


class Pagina(unittest.TestCase):
    def test_examen_lee_solo_la_tabla_de_examen(self):
        texto = ("Liga MX · examen: 10 partidos. Algo.\n  mercado Modelo\n"
                 "  total 9.5     0.7074  0.7041  0.6958   42.9/ 47.5%  no demostrado\n"
                 "Liga MX · partidos nuevos 2026: 5 partidos.\n"
                 "  total 9.5     0.6851  0.7177  0.6801   53.8/ 64.7%  no demostrado\n")
        self.assertEqual(pagina.examen(texto), {"MX": {"total 9.5": [42.9, 47.5]}})

    def test_recientes_del_mas_nuevo_al_mas_viejo(self):
        x = {"hist_goles": [{"local": "A", "visita": "B", "goles_local": 1, "goles_visita": 0},
                            {"local": "C", "visita": "A", "goles_local": 3, "goles_visita": 2}]}
        self.assertEqual(pagina.recientes(x, "A"), {"goles": [[2, 3], [1, 0]], "esq": []})

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_lectura_mas_o_menos(self):
        codigo = ("const m=require(process.argv[1]);console.log(JSON.stringify([m.lectura(.7,true,false).lado,"
                  "m.lectura(.3,true,false).lado,m.lectura(.53,true,false).lado,m.lectura(.9,false,false).lado,"
                  "m.pasaron([[5,4],[2,9]],4.5,'propio'),m.pasaron([[5,4],[2,9]],9.5,'total')]))")
        x = json.loads(subprocess.run(["node", "-e", codigo, str(JS)], capture_output=True, text=True,
                                      check=True).stdout)
        self.assertEqual(x, ["mas", "menos", None, None, [1, 2], [1, 2]])

    def test_distribuciones_suman_uno(self):
        d = pagina.esquinas(5.5, 4.5, 12, 20)
        for k in d:
            self.assertAlmostEqual(sum(d[k]), 1, delta=0.01)
        g = pagina.goles(1.5, 1.1, -0.05)
        self.assertAlmostEqual(sum(g["total"]), 1, delta=0.01)

    def test_nivel_corrige_cuando_se_queda_corto(self):
        base = {"k": 0.0, "arrastre": 1.0, "pausa": 1.0, "peso_esquinas": 1.0}
        partidos = [{"fecha": "2026-%02d-%02d" % (1 + i // 28, 1 + i % 28), "temporada": 2026, "local": "A",
                     "visita": "B", "esquinas_local": 8, "esquinas_visita": 6, "tiros_local": None,
                     "tiros_visita": None, "ventaja": 0.0} for i in range(120)]
        sin = q.recorrer(partidos, dict(base, liga_n=2400, nivel=0.0))[0]
        con = q.recorrer(partidos, dict(base, liga_n=2400, nivel=1.0))[0]
        self.assertEqual(sin[:50], con[:50])          # sin historia suficiente no corrige
        self.assertGreaterEqual(sum(con[-1]), sum(sin[-1]))

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_cuentas_de_la_pagina(self):
        codigo = ("const m=require(process.argv[1]),x=m.deLinea([.2,.3,.5],1,'mas');"
                  "console.log(JSON.stringify([x,m.veredicto({p:.6,empate:0},2,false,false,null)[0],"
                  "m.veredicto({p:.6,empate:0},2,true,false,null)[0],m.veredicto({p:.6,empate:0},2,true,true,null)[0]]))")
        x = json.loads(subprocess.run(["node", "-e", codigo, str(JS)], capture_output=True, text=True,
                                      check=True).stdout)
        self.assertAlmostEqual(x[0]["p"], .5)
        self.assertAlmostEqual(x[0]["empate"], .3)
        self.assertEqual(x[1:], ["aviso", "ok", "aviso"])


if __name__ == "__main__":
    unittest.main()
