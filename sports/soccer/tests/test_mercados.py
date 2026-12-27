import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from sports.soccer import evaluar_mercados as e, historial, mercados as s, modelo as m, pagina

JS = Path(__file__).resolve().parents[3] / "docs" / "soccer.js"


class Mercados(unittest.TestCase):
    def test_resultado_cuadra_con_la_tabla_de_marcadores(self):
        mat = m.matriz(1.6, 1.1, -0.05)
        r = s.resultado(mat)
        self.assertAlmostEqual(sum(r["tres"]), 1)
        for mio, suyo in zip(r["tres"], m.mercados(mat)["tres"]):
            self.assertAlmostEqual(mio, suyo)
        # -0.5 es ganar; -1 devuelve cuando gana por uno; el complemento de -1.5 es la visita +1.5
        dif = s.margen(mat)
        self.assertAlmostEqual(s.handicap(dif, -0.5)[0], r["tres"][0])
        self.assertAlmostEqual(r["handicap"][-1.0][1], dif[1])
        self.assertAlmostEqual(r["handicap"][-1.5][0] + sum(v for k, v in dif.items() if k <= 1), 1)
        self.assertAlmostEqual(r["ambos"], 1 - sum(mat[0]) - sum(f[0] for f in mat) + mat[0][0])

    def test_devuelto_no_cuenta(self):
        pred = s.resultado(m.matriz(1.4, 1.2))
        empate = {"goles_local": 1, "goles_visita": 1}
        self.assertIsNone(e.medir_resultado(pred, empate, "sin empate"))
        self.assertIsNotNone(e.medir_resultado(pred, empate, "handicap"))

    def test_mitades_y_tarjetas_salen_del_historial(self):
        with tempfile.TemporaryDirectory() as raiz:
            db = historial.abrir(raiz)
            columnas = ("liga,fecha,temporada,local,visita,goles_local,goles_visita,ht_local,ht_visita,"
                        "amarillas_local,amarillas_visita,rojas_local,rojas_visita")
            poner = "INSERT INTO partidos(%s) VALUES(%s)" % (columnas, ",".join("?" * 13))
            db.execute(poner, ("MX", "2025-08-01", 2025, "A", "B", 3, 1, 1, 1, 2, 3, 1, 0))
            db.execute(poner, ("MX", "2025-08-02", 2025, "C", "D", 0, 0, None, None, None, 1, 0, 0))
            db.commit()
            primera, segunda = (s.cargar_mitad(db, "MX", t) for t in s.MITADES)
            tarjetas = s.cargar_tarjetas(db, "MX", {"k": 0.02, "arrastre": 0.8, "pausa": 1.0, "peso_goles": 1.0})
            db.close()
        self.assertEqual((len(primera), primera[0]["goles_local"], primera[0]["goles_visita"]), (1, 1, 1))
        self.assertEqual((segunda[0]["goles_local"], segunda[0]["goles_visita"]), (2, 0))
        self.assertEqual((len(tarjetas), tarjetas[0]["esquinas_local"], tarjetas[0]["esquinas_visita"]), (1, 3, 3))

    def test_sin_historia_suficiente_no_se_ajusta_y_prestado_no_activa(self):
        partidos = [{"fecha": str(date(2023, 8, 1) + timedelta(i)), "temporada": 2023, "local": "A", "visita": "B",
                     "goles_local": 1, "goles_visita": 0, "puerta_local": None, "puerta_visita": None,
                     "momio_local": None} for i in range(400)]
        self.assertIsNone(e.ajustar_mitad(partidos))
        pred = {i: s.resultado(m.matriz(2.0, 0.5)) for i in range(400)}
        mala = {i: s.resultado(m.matriz(0.5, 2.0)) for i in range(400)}
        for apagado, activo in ((False, True), (True, False)):
            res = e.comparar(partidos, list(range(400)), {"Modelo": pred, "Liga": mala}, ("tres",),
                             e.medir_resultado, apagado)
            self.assertEqual(res["tres"]["activo"], activo)

    def test_activos_guardados_solo_de_ligas_con_datos_propios(self):
        d = json.loads(e.PARAMETROS.read_text(encoding="utf-8"))
        for liga, activos in d["activos"].items():
            for mercado in activos:
                prefijo = mercado.split()[0]
                if prefijo in ("1t", "2t", "tj"):
                    self.assertFalse(d["ligas"][prefijo][liga].get("prestado"), (liga, mercado))

    @unittest.skipUnless(shutil.which("node"), "sin node")
    def test_apuestas_de_la_pagina_coinciden_con_python(self):
        d, l = pagina.goles(1.6, 1.1, -0.05), pagina.goles(1.3, 1.3, -0.05)
        codigo = """const m=require(process.argv[1]),[d,l]=JSON.parse(process.argv[2]);
const a=(c,n,act,pre)=>m.apuesta(d,l,act||[],pre||"",c,n===undefined?null:n);
console.log(JSON.stringify([a("gl",null,["tres"]),a("gl"),a("hv",1.5,["handicap"]),a("hl",-1,["handicap"]),
a("hl",-2,["handicap"]),a("hl",-0.5,["tres"]),a("hl",0.25),a("gl",null,["tres"],"1t "),a("tm",2.5,["total 2.5"])]))"""
        x = json.loads(subprocess.run(["node", "-e", codigo, str(JS), json.dumps([d, l])], capture_output=True,
                                      text=True, check=True).stdout)
        r = s.resultado(m.matriz(1.6, 1.1, -0.05))
        self.assertAlmostEqual(x[0]["p"], r["tres"][0], 2)
        self.assertTrue(x[0]["activo"])
        self.assertAlmostEqual(x[1]["p"], s.resultado(m.matriz(1.3, 1.3, -0.05))["tres"][0], 2)  # apagado: la liga
        self.assertFalse(x[1]["activo"])
        self.assertAlmostEqual(x[2]["p"], 1 - r["handicap"][-1.5][0], 2)
        self.assertAlmostEqual(x[3]["empate"], r["handicap"][-1.0][1], 2)
        self.assertFalse(x[4]["activo"])   # -2 no se examinó
        self.assertTrue(x[5]["activo"])    # -0.5 es el ganador a 3 vías
        self.assertIsNone(x[6])            # líneas de cuarto no
        self.assertFalse(x[7]["activo"])   # activar el partido no activa la mitad
        self.assertTrue(x[8]["activo"])


if __name__ == "__main__":
    unittest.main()
