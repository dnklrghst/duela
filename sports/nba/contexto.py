"""Descanso y viaje calculados con el calendario guardado."""
from datetime import date
from math import asin, cos, radians, sin, sqrt

# Ubicación aproximada de cada arena (latitud, longitud)
SEDES = {
 "ATL": (33.76, -84.40), "BOS": (42.37, -71.06), "BKN": (40.68, -73.98), "CHA": (35.23, -80.84),
 "CHI": (41.88, -87.67), "CLE": (41.50, -81.69), "DAL": (32.79, -96.81), "DEN": (39.75, -105.01),
 "DET": (42.34, -83.06), "GS": (37.77, -122.39), "HOU": (29.75, -95.36), "IND": (39.76, -86.16),
 "LAC": (33.94, -118.34), "LAL": (34.04, -118.27), "MEM": (35.14, -90.05), "MIA": (25.78, -80.19),
 "MIL": (43.04, -87.92), "MIN": (44.98, -93.28), "NO": (29.95, -90.08), "NY": (40.75, -73.99),
 "OKC": (35.46, -97.52), "ORL": (28.54, -81.38), "PHI": (39.90, -75.17), "PHX": (33.45, -112.07),
 "POR": (45.53, -122.67), "SAC": (38.58, -121.50), "SA": (29.43, -98.44), "TOR": (43.64, -79.38),
 "UTAH": (40.77, -111.90), "WSH": (38.90, -77.02),
}


def km(a, b):
    if a not in SEDES or b not in SEDES:
        return None
    (la1, lo1), (la2, lo2) = [tuple(map(radians, SEDES[x])) for x in (a, b)]
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return round(2 * 6371 * asin(sqrt(h)))


def descanso(db, equipo, sede_hoy, dia):
    """Días libres, partidos en los 6 días previos y km desde la sede anterior."""
    filas = db.execute("SELECT dia, local FROM partidos WHERE (local=? OR visita=?) AND dia<? AND estado='final' "
                       "ORDER BY dia DESC LIMIT 6", (equipo, equipo, dia.isoformat())).fetchall()
    if not filas:
        return None
    ultimo = date.fromisoformat(filas[0][0])
    libres = (dia - ultimo).days - 1
    if libres > 15:  # inicio de temporada: no aplica
        return None
    recientes = sum(1 for d, _ in filas if (dia - date.fromisoformat(d)).days <= 6)
    return {"libres": libres, "en_6_dias": recientes, "km": km(filas[0][1], sede_hoy)}
