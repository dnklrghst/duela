"""Comprueba que la página PUBLICADA ya muestra los datos nuevos."""
import json
import time
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError


def leer_publicado(url, espera=15):
    sep = "&" if "?" in url else "?"
    req = Request(url + sep + "x=" + str(int(time.time() * 1000)),
                  headers={"User-Agent": "Duela-verificador/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=espera) as f:
        return json.loads(f.read().decode("utf-8"))


def esperar_publicacion(url, generado_esperado, limite=420, intervalo=15, hablar=print):
    """Devuelve (ok, mensaje). GitHub Pages suele tardar de 1 a 3 minutos."""
    inicio = time.time()
    ultimo = "sin respuesta todavía"
    while time.time() - inicio < limite:
        try:
            datos = leer_publicado(url)
            if datos.get("generado") == generado_esperado:
                return True, "La página publicada ya muestra la actualización nueva."
            ultimo = "la página aún muestra la actualización de " + str(datos.get("generado"))
        except HTTPError as e:
            ultimo = "la página respondió con error " + str(e.code)
        except (URLError, OSError, ValueError) as e:
            ultimo = "no se pudo leer la página (" + str(e)[:80] + ")"
        hablar("   esperando a GitHub Pages... " + ultimo)
        time.sleep(intervalo)
    return False, ("Pasaron " + str(limite // 60) + " minutos y " + ultimo + ". "
                   "Revisa en GitHub: Settings > Pages (rama main, carpeta /docs) y la pestaña Actions.")
