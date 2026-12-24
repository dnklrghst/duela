"""Instalación guiada: conecta esta carpeta con tu repositorio de GitHub."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util, publicar  # noqa: E402


def preguntar(texto, defecto=""):
    resp = input(texto + (" [" + defecto + "]" if defecto else "") + ": ").strip()
    return resp or defecto


def configurar(raiz, usuario, repositorio, nombre=None, correo=None, remoto=None):
    cfg = util.leer_json(raiz / "config.json", {}) or {}
    cfg.update(usuario=usuario, repositorio=repositorio, rama="main")
    util.guardar_json(raiz / "config.json", cfg)
    publicar.preparar_repo(raiz)
    url = remoto or "https://github.com/{u}/{r}.git".format(u=usuario, r=repositorio)
    if publicar.git(["remote", "get-url", "origin"], raiz).returncode == 0:
        publicar.git(["remote", "set-url", "origin", url], raiz)
    else:
        publicar.git(["remote", "add", "origin", url], raiz)
    if nombre and publicar.git(["config", "user.name"], raiz).stdout.strip() == "":
        publicar.git(["config", "user.name", nombre], raiz)
    if correo and publicar.git(["config", "user.email"], raiz).stdout.strip() == "":
        publicar.git(["config", "user.email", correo], raiz)
    return url


def main():
    print("== Instalación de Duela NBA ==")
    if util.carpeta_peligrosa(RAIZ):
        print("ALTO: esta carpeta está en OneDrive. Muévela a C:\\Duela y vuelve a abrir Instalar.cmd.")
        return 2
    cfg = util.leer_json(RAIZ / "config.json", {}) or {}
    usuario = preguntar("Tu usuario de GitHub", cfg.get("usuario", ""))
    repo = preguntar("Nombre del repositorio vacío que creaste", cfg.get("repositorio", "duela"))
    nombre = preguntar("Tu nombre (para firmar los cambios)", "Duela")
    correo = preguntar("Tu correo de GitHub", "")
    if not usuario or not repo:
        print("Faltan datos.")
        return 1
    url = configurar(RAIZ, usuario, repo, nombre, correo or "duela@example.com")
    print("Conectado con " + url)
    print("\nAhora haz doble clic en Actualizar.cmd. La primera vez se abrirá el navegador para que "
          "inicies sesión en GitHub.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
