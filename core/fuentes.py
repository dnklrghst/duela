"""Una sola función de consulta: caché, pausa, un reintento y último dato bueno."""
import hashlib
import json
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

NO_REINTENTAR = (403, 404, 429)


class ErrorFuente(Exception):
    def __init__(self, mensaje, codigo=None):
        super().__init__(mensaje)
        self.codigo = codigo


def descargar(url, espera):
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 (Duela)", "Accept": "application/json"})
    with urlopen(req, timeout=espera) as f:
        return json.loads(f.read().decode("utf-8"))


class Consulta:
    def __init__(self, carpeta, pausa=2.0, espera=12, bajar=descargar):
        self.carpeta = Path(carpeta)
        self.pausa, self.espera, self.bajar = pausa, espera, bajar
        self.bloqueadas = set()  # servidores que respondieron 403 o 429 en esta corrida

    def pedir(self, url, vigencia_s=0, guardar=True):
        """Devuelve (datos, vencido, motivo)."""
        ruta = self.carpeta / (hashlib.sha1(url.encode()).hexdigest() + ".json")
        previo = None
        if ruta.exists():
            try:
                previo = json.loads(ruta.read_text(encoding="utf-8"))
                if time.time() - ruta.stat().st_mtime < vigencia_s:
                    return previo, False, ""
            except ValueError:
                previo = None
        servidor = url.split("/")[2]
        motivo, codigo = "fuente bloqueada en esta corrida", 429
        if servidor not in self.bloqueadas:
            for _ in range(2):
                time.sleep(self.pausa)
                try:
                    datos = self.bajar(url, self.espera)
                    if guardar:
                        self.carpeta.mkdir(parents=True, exist_ok=True)
                        ruta.write_text(json.dumps(datos), encoding="utf-8")
                    return datos, False, ""
                except HTTPError as e:
                    motivo, codigo = "error %s" % e.code, e.code
                    if e.code in (403, 429):
                        self.bloqueadas.add(servidor)
                    if e.code in NO_REINTENTAR:
                        break
                except (URLError, OSError, ValueError) as e:
                    motivo, codigo = str(e)[:80], None
        if previo is not None:
            return previo, True, motivo
        raise ErrorFuente(servidor + ": " + motivo, codigo)
