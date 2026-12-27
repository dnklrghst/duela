"""Lector del reporte oficial de lesiones de la NBA (PDF)."""
import io
import re
import time
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_{}.pdf"
EQUIPOS = [
    "Atlanta Hawks", "Boston Celtics", "Brooklyn Nets", "Charlotte Hornets", "Chicago Bulls",
    "Cleveland Cavaliers", "Dallas Mavericks", "Denver Nuggets", "Detroit Pistons", "Golden State Warriors",
    "Houston Rockets", "Indiana Pacers", "LA Clippers", "Los Angeles Lakers", "Memphis Grizzlies", "Miami Heat",
    "Milwaukee Bucks", "Minnesota Timberwolves", "New Orleans Pelicans", "New York Knicks",
    "Oklahoma City Thunder", "Orlando Magic", "Philadelphia 76ers", "Phoenix Suns", "Portland Trail Blazers",
    "Sacramento Kings", "San Antonio Spurs", "Toronto Raptors", "Utah Jazz", "Washington Wizards"]
PATRON = re.compile(
    r"(?P<fecha>\b\d\d/\d\d/\d{4}\b)|(?P<equipo>" + "|".join(EQUIPOS) + r")|(?P<falta>NOT YET SUBMITTED)|"
    r"(?P<apellido>(?:(?:Van|De|Da|Del|St\.) )?[A-Z][\w'’\-]*(?: (?:Jr\.?|Sr\.?|III|II|IV))?), "
    r"(?P<nombre>[A-Z][\w'’.\-]*) (?P<estado>Available|Out|Questionable|Doubtful|Probable)\b")


def leer_texto(texto):
    """Devuelve {fecha: {equipo: [jugadores] o None si no ha entregado}}."""
    t = " ".join(texto.split())
    # Los apellidos largos con guion llegan partidos en dos renglones ("Gilgeous- Alexander") o con otro tipo de guion
    t = re.sub("[\u00ad\u2010\u2011\u2012\u2013]", "-", t)
    t = re.sub(r"(?<=[A-Za-z])- ?(?=[A-Z][a-z])", "-", t)
    t = re.sub(r"Injury Report: \S+ \S+ [AP]M Page \d+ of \d+", " ", t)
    salida, fecha, equipo = {}, None, None
    for m in PATRON.finditer(t):
        if m["fecha"]:
            mes, dia, anio = m["fecha"].split("/")
            fecha = "%s-%s-%s" % (anio, mes, dia)
        elif m["equipo"]:
            equipo = m["equipo"]
            salida.setdefault(fecha, {}).setdefault(equipo, [])
        elif equipo and m["falta"]:
            salida[fecha][equipo] = None
        elif equipo and salida[fecha].get(equipo) is not None:
            salida[fecha][equipo].append({"jugador": m["nombre"] + " " + m["apellido"],
                                          "estado": m["estado"], "fuente": "NBA oficial"})
    return salida


def leer_pdf(contenido):
    from pypdf import PdfReader
    return leer_texto("\n".join(p.extract_text() for p in PdfReader(io.BytesIO(contenido)).pages))


def nombres_recientes(ahora, intentos=16):
    """Nombres de los últimos reportes posibles (cada 15 minutos, hora del este)."""
    t = ahora - timedelta(hours=5)
    t = t.replace(minute=t.minute // 15 * 15, second=0, microsecond=0)
    for _ in range(intentos):
        yield t.strftime("%Y-%m-%d_%I_%M%p")
        t -= timedelta(minutes=15)


def bajar_reporte(ahora, pausa=0.5):
    """Devuelve (contenido, nombre) del reporte más reciente, o (None, motivo)."""
    motivo = "no se encontró un reporte reciente"
    for nombre in nombres_recientes(ahora):
        try:
            req = Request(BASE.format(nombre), headers={"User-Agent": "Mozilla/5.0 (Duela)"})
            with urlopen(req, timeout=15) as f:
                return f.read(), nombre
        except HTTPError as e:
            if e.code == 429:
                return None, "la NBA pidió parar (429)"
            motivo = "error %s" % e.code
        except (URLError, OSError) as e:
            return None, str(e)[:80]
        time.sleep(pausa)
    return None, motivo
