"""Subir a GitHub de forma segura: nunca fuerza la subida y explica los errores."""
import os
import shutil
import subprocess

TRADUCCIONES = [
    (("non-fast-forward", "fetch first", "[rejected]", "failed to push some refs"),
     "GitHub tiene cambios que esta carpeta no tiene. Casi siempre significa que OTRA copia del proyecto "
     "(otra carpeta, otra computadora o una tarea programada vieja) también publica en este repositorio. "
     "Deja una sola copia publicando y desactiva la otra tarea."),
    (("Authentication failed", "could not read Username", "terminal prompts disabled", "403"),
     "GitHub no reconoció tu sesión. Cierra y vuelve a ejecutar Instalar.cmd para iniciar sesión en el navegador."),
    (("Permission denied (publickey)",),
     "Falta la llave SSH. Usa la dirección https del repositorio (Instalar.cmd la configura así)."),
    (("Repository not found", "not found"),
     "GitHub no encuentra ese repositorio. Revisa el usuario y el nombre en config.json."),
    (("index.lock",),
     "Hay otro programa usando Git en esta carpeta. Cierra otras ventanas y, si la carpeta está en OneDrive, "
     "muévela a C:\\Duela."),
    (("unable to unlink", "Unlink of file", "unable to create file", "Permission denied"),
     "Windows no deja modificar un archivo. Suele pasar en carpetas sincronizadas con OneDrive: usa C:\\Duela."),
    (("GH001", "file is too large", "larger than"),
     "Hay un archivo demasiado grande para GitHub. Avísame cuál es."),
    (("Could not resolve host", "unable to access"),
     "No hay conexión con GitHub. Revisa tu internet."),
]


def traducir_error(texto):
    for claves, mensaje in TRADUCCIONES:
        if any(c.lower() in texto.lower() for c in claves):
            return mensaje
    return "Error de Git no reconocido. Copia el texto de arriba y mándalo para diagnosticarlo."


def git(args, cwd, entrada=None):
    env = dict(os.environ, GIT_EDITOR="true", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git"] + args, cwd=str(cwd), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, input=entrada)


class ErrorPublicar(Exception):
    pass


def _ok(r, paso):
    if r.returncode != 0:
        detalle = (r.stdout + "\n" + r.stderr).strip()
        raise ErrorPublicar(paso + " falló.\n---\n" + detalle + "\n---\n" + traducir_error(detalle))
    return r


def preparar_repo(raiz, rama="main"):
    if shutil.which("git") is None:
        raise ErrorPublicar("Git no está instalado. Instálalo desde https://git-scm.com/download/win")
    if not (raiz / ".git").exists():
        _ok(git(["init"], raiz), "git init")
    git(["symbolic-ref", "HEAD", "refs/heads/" + rama], raiz)


def conflictos(raiz):
    r = git(["diff", "--name-only", "--diff-filter=U"], raiz)
    return [x for x in r.stdout.split("\n") if x.strip()]


def publicar(raiz, mensaje, rama="main", archivo_generado="docs/datos.json", hablar=print):
    """add + commit + traer cambios + subir. Devuelve el identificador del commit publicado."""
    preparar_repo(raiz, rama)
    if git(["remote", "get-url", "origin"], raiz).returncode != 0:
        raise ErrorPublicar("Esta carpeta no está conectada a GitHub. Ejecuta Instalar.cmd.")
    _ok(git(["add", "-A"], raiz), "git add")
    if git(["diff", "--cached", "--quiet"], raiz).returncode != 0:
        _ok(git(["commit", "-m", mensaje], raiz), "git commit")
    hay_remoto = git(["ls-remote", "--heads", "origin", rama], raiz)
    _ok(hay_remoto, "consultar GitHub")
    if hay_remoto.stdout.strip():
        r = git(["pull", "--rebase", "origin", rama], raiz)
        if r.returncode != 0:
            pendientes = conflictos(raiz)
            if pendientes and all(x in (archivo_generado, "docs/nfl.json", "docs/nhl.json") or x.startswith("docs/picks/")
                                  for x in pendientes):
                hablar("   Otra copia publicó antes; conservo los archivos generados más nuevos.")
                for x in pendientes:
                    if git(["checkout", "--theirs", x], raiz).returncode == 0:
                        _ok(git(["add", x], raiz), "resolver conflicto")
                    else:  # aquí ya se había borrado ese archivo
                        _ok(git(["rm", "-q", "--ignore-unmatch", x], raiz), "resolver conflicto")
                _ok(git(["rebase", "--continue"], raiz), "continuar rebase")
            else:
                git(["rebase", "--abort"], raiz)
                detalle = (r.stdout + "\n" + r.stderr).strip()
                raise ErrorPublicar("Hay cambios distintos en los mismos archivos en GitHub y aquí. "
                                    "No se subió nada para no perder trabajo.\n---\n" + detalle)
    _ok(git(["push", "-u", "origin", rama], raiz), "git push")
    local = _ok(git(["rev-parse", "HEAD"], raiz), "leer commit").stdout.strip()
    remoto = _ok(git(["ls-remote", "origin", "refs/heads/" + rama], raiz), "confirmar en GitHub").stdout.split()
    if not remoto or remoto[0] != local:
        raise ErrorPublicar("GitHub no muestra el commit que se acaba de subir. No se considera publicado.")
    return local
