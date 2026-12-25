"""Actualiza los datos, los sube a GitHub y verifica que la página publicada cambió."""
import os
import subprocess
import sys
from pathlib import Path

from core import util, publicar, verificar
from core.fuentes import Consulta
from sports.nba import datos as nba, estimado

RAIZ = Path(__file__).resolve().parent
VERSION_FASE = 2


def separar_picks(raiz, datos):
    """Guarda los picks de cada partido en docs/picks/ para que datos.json quede ligero."""
    carpeta = raiz / "docs" / "picks"
    partidos = datos.get("partidos") or []
    for p in partidos:
        x = p.pop("picks", None)
        if x is None:
            if p.get("estado") != "pre":
                p.pop("picks_archivo", None)  # no se muestran líneas vencidas
            continue
        nombre = "%s-%s-%s.json" % (datos.get("jornada"), p["visita"], p["local"])
        util.guardar_json(carpeta / nombre, x)
        p["picks_archivo"] = "picks/" + nombre
    usados = {p["picks_archivo"].split("/")[-1] for p in partidos if p.get("picks_archivo")}
    for viejo in carpeta.glob("*.json"):
        if viejo.name not in usados:
            viejo.unlink()


def generar_datos(raiz):
    """Arma docs/datos.json.
    Si algo fallara, docs/datos.json no se toca y la página sigue mostrando el último dato bueno."""
    ruta = raiz / "docs" / "datos.json"
    previo = util.leer_json(ruta, {}) or {}
    cfg = util.cargar_config(raiz)
    datos = {
        "proyecto": "Duela NBA",
        "fase": VERSION_FASE,
        "estado": "prueba",
        "generado": util.ahora_utc().isoformat(timespec="seconds"),
        "numero": int(previo.get("numero", 0)) + 1,
        "avisos": [],
    }
    if not cfg.get("sin_red"):
        consulta = Consulta(raiz / "datos" / "cache", cfg.get("pausa_s", 2), cfg.get("espera_s", 12))
        datos.update(nba.actualizar(raiz, consulta, cfg, util.ahora_utc(), previo, util.hablar,
                                    bajar_csv=estimado.bajar_csv))
    separar_picks(raiz, datos)
    util.guardar_json(ruta, datos)
    return datos


def pruebas_pasan(raiz):
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=str(raiz),
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONUTF8="1"))
    if r.returncode:
        util.hablar((r.stdout + r.stderr)[-4000:])
    return r.returncode == 0


def url_datos(cfg):
    base = cfg.get("url_publica") or "https://{u}.github.io/{r}".format(u=cfg["usuario"], r=cfg["repositorio"])
    return base.rstrip("/") + "/datos.json"


def principal(raiz=RAIZ, argumentos=()):
    hablar = util.hablar
    sin_subir = "--sin-subir" in argumentos
    cfg = util.cargar_config(raiz)
    hablar("== Duela NBA: actualización ==")
    if util.carpeta_peligrosa(raiz) and "--ignorar-onedrive" not in argumentos:
        hablar("ALTO: esta carpeta está dentro de OneDrive. OneDrive puede bloquear archivos de Git y "
               "causar fallos al subir.\nMueve la carpeta a C:\\Duela y vuelve a intentar.")
        return 2
    hablar("[1/4] Generando datos...")
    try:
        datos = generar_datos(raiz)
    except Exception as e:
        hablar("No se pudieron generar datos nuevos: " + str(e) + "\nLa página conserva el último dato bueno.")
        return 1
    hablar("      Actualización número " + str(datos["numero"]) + " · " + datos["generado"])
    if sin_subir:
        hablar("Listo (sin subir, a petición).")
        return 0
    hablar("[2/4] Subiendo a GitHub (sin forzar)...")
    try:
        commit = publicar.publicar(raiz, "Actualización " + datos["generado"], cfg.get("rama", "main"), hablar=hablar)
    except publicar.ErrorPublicar as e:
        hablar("NO SE PUBLICÓ.\n" + str(e))
        return 1
    hablar("      Subido y confirmado en GitHub: " + commit[:8])
    hablar("[3/4] Verificando la página publicada (puede tardar 1 a 3 minutos)...")
    ok, msg = verificar.esperar_publicacion(url_datos(cfg), datos["generado"],
                                            limite=int(cfg.get("limite_verificacion_s", 420)),
                                            intervalo=int(cfg.get("intervalo_verificacion_s", 15)), hablar=hablar)
    hablar(("[4/4] LISTO: " if ok else "[4/4] PROBLEMA: ") + msg)
    util.guardar_json(raiz / "datos" / "ultima_verificacion.json",
                      {"ok": ok, "mensaje": msg, "generado": datos["generado"]})
    return 0 if ok else 1


if __name__ == "__main__":
    util.hablar("Probando el programa antes de actualizar...")
    if not pruebas_pasan(RAIZ):
        util.hablar("NO SE ACTUALIZÓ: una prueba falló. La página conserva el último dato bueno.")
        sys.exit(1)
    sys.exit(principal(RAIZ, sys.argv[1:]))
