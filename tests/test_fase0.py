import json, os, shutil, subprocess, sys, tempfile, threading, unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import actualizar  # noqa: E402
from core import publicar, util, verificar  # noqa: E402
from herramientas import configurar  # noqa: E402


def git(args, cwd):
    return subprocess.run(["git"] + args, cwd=str(cwd), capture_output=True, text=True)


def copiar(destino):
    shutil.copytree(RAIZ, destino, ignore=shutil.ignore_patterns(".git", "__pycache__", "datos", "privado"))
    (Path(destino) / "datos").mkdir(exist_ok=True)


class Silencio:
    def __call__(self, *a, **k):
        pass


def servir(carpeta):
    class H(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(H, directory=str(carpeta)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class Fase0(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.remoto = self.tmp / "remoto.git"
        git(["init", "--bare", "-b", "main", str(self.remoto)], self.tmp)
        self.a = self.tmp / "A"
        copiar(self.a)
        configurar.configurar(self.a, "u", "r", "Prueba", "p@e.com", remoto=str(self.remoto))
        util.guardar_json(self.a / "config.json", dict(util.leer_json(self.a / "config.json"),
                          limite_verificacion_s=3, intervalo_verificacion_s=1, sin_red=True))
        self.srv = None

    def tearDown(self):
        if self.srv:
            self.srv.shutdown()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def cfg_url(self, carpeta, docs):
        self.srv = servir(docs)
        cfg = util.leer_json(carpeta / "config.json")
        cfg["url_publica"] = "http://127.0.0.1:%d" % self.srv.server_address[1]
        util.guardar_json(carpeta / "config.json", cfg)

    def test_genera_datos_y_numero_sube(self):
        d1 = actualizar.generar_datos(self.a)
        d2 = actualizar.generar_datos(self.a)
        self.assertEqual(d2["numero"], d1["numero"] + 1)
        self.assertEqual(util.leer_json(self.a / "docs" / "datos.json")["generado"], d2["generado"])

    def test_publica_y_verifica(self):
        self.cfg_url(self.a, self.a / "docs")
        inicial = (util.leer_json(self.a / "docs" / "datos.json") or {}).get("numero", 0)
        self.assertEqual(actualizar.principal(self.a, ["--ignorar-onedrive"]), 0)
        self.assertEqual(actualizar.principal(self.a, ["--ignorar-onedrive"]), 0)
        remoto = git(["--git-dir", str(self.remoto), "show", "main:docs/datos.json"], self.tmp).stdout
        self.assertEqual(json.loads(remoto)["numero"], inicial + 2)

    def test_conflicto_de_otra_copia_se_resuelve(self):
        self.cfg_url(self.a, self.a / "docs")
        self.assertEqual(actualizar.principal(self.a, ["--ignorar-onedrive"]), 0)
        b = self.tmp / "B"
        git(["clone", str(self.remoto), str(b)], self.tmp)
        git(["config", "user.email", "b@e.com"], b)
        git(["config", "user.name", "B"], b)
        self.assertEqual(actualizar.principal(self.a, ["--ignorar-onedrive"]), 0)   # A publica numero 2
        actualizar.generar_datos(b)                                                  # B genera su propio numero 2
        sha = publicar.publicar(b, "desde B", hablar=Silencio())
        self.assertTrue(sha)
        remoto = git(["--git-dir", str(self.remoto), "show", "main:docs/datos.json"], self.tmp).stdout
        self.assertEqual(json.loads(remoto)["generado"], util.leer_json(b / "docs" / "datos.json")["generado"])

    def test_no_sube_si_hay_cambios_ajenos_en_codigo(self):
        self.cfg_url(self.a, self.a / "docs")
        self.assertEqual(actualizar.principal(self.a, ["--ignorar-onedrive"]), 0)
        b = self.tmp / "B"
        git(["clone", str(self.remoto), str(b)], self.tmp)
        git(["config", "user.email", "b@e.com"], b)
        git(["config", "user.name", "B"], b)
        (b / "actualizar.py").write_text("# cambio de B\n", encoding="utf-8")
        publicar.publicar(b, "codigo B", hablar=Silencio())
        (self.a / "actualizar.py").write_text("# cambio de A\n", encoding="utf-8")
        with self.assertRaises(publicar.ErrorPublicar):
            publicar.publicar(self.a, "codigo A", hablar=Silencio())
        self.assertNotIn(b"cambio de A", git(["--git-dir", str(self.remoto), "show", "main:actualizar.py"], self.tmp).stdout.encode())

    def test_verificacion_falla_si_la_pagina_no_cambia(self):
        viejo = self.tmp / "viejo"
        viejo.mkdir()
        (viejo / "datos.json").write_text(json.dumps({"generado": "OTRA"}), encoding="utf-8")
        self.srv = servir(viejo)
        url = "http://127.0.0.1:%d/datos.json" % self.srv.server_address[1]
        ok, msg = verificar.esperar_publicacion(url, "NUEVA", limite=2, intervalo=1, hablar=Silencio())
        self.assertFalse(ok)
        self.assertIn("Settings", msg)

    def test_detecta_onedrive(self):
        self.assertTrue(util.carpeta_peligrosa(Path("C:/Users/x/OneDrive/Desktop/Duela")))
        self.assertFalse(util.carpeta_peligrosa(Path("C:/Duela")))

    def test_traduce_errores(self):
        self.assertIn("OTRA copia", publicar.traducir_error("! [rejected] main -> main (non-fast-forward)"))
        self.assertIn("OneDrive", publicar.traducir_error("error: unable to unlink old 'x'"))

    def test_sin_remoto_da_mensaje_claro(self):
        c = self.tmp / "C"
        copiar(c)
        with self.assertRaises(publicar.ErrorPublicar) as e:
            publicar.publicar(c, "x", hablar=Silencio())
        self.assertIn("Instalar.cmd", str(e.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
