"""NFL: lo que se pierde si no se guarda antes del partido: lesionados, quarterback esperado y pronóstico.

Cada foto lleva su hora, solo se guarda si cambió y no se puede modificar ni borrar.
Clima: Open-Meteo (gratis solo para uso no comercial). Viento en mph, temperatura en °F, lluvia en mm.
"""
import json
from datetime import timedelta

from sports.nfl import recolector as r

LESIONES = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries"
CLIMA = ("https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=temperature_2m,"
         "precipitation,precipitation_probability,wind_speed_10m,wind_gusts_10m&wind_speed_unit=mph"
         "&temperature_unit=fahrenheit&timezone=GMT&start_date={a}&end_date={b}")

# Coordenadas aproximadas por estadio (identificadores de nflverse)
ESTADIOS = {
    "ATL97": (33.755, -84.401), "BAL00": (39.278, -76.623), "BOS00": (42.091, -71.264), "BUF00": (42.774, -78.787),
    "CAR00": (35.226, -80.853), "CHI98": (41.862, -87.617), "CIN00": (39.095, -84.516), "CLE00": (41.506, -81.699),
    "DAL00": (32.748, -97.093), "DEN00": (39.744, -105.020), "DET00": (42.340, -83.046), "GNB00": (44.501, -88.062),
    "HOU00": (29.685, -95.411), "IND00": (39.760, -86.164), "JAX00": (30.324, -81.637), "KAN00": (39.049, -94.484),
    "LAX01": (33.953, -118.339), "LON00": (51.556, -0.280), "LON02": (51.604, -0.066), "MEX00": (19.303, -99.150),
    "MIA00": (25.958, -80.239), "MIN01": (44.974, -93.258), "NAS00": (36.166, -86.771), "NOR00": (29.951, -90.081),
    "NYC01": (40.814, -74.074), "PHI00": (39.901, -75.167), "PHO00": (33.528, -112.263), "PIT00": (40.447, -80.016),
    "RIO00": (-22.912, -43.230), "SEA00": (47.595, -122.332), "SFO01": (37.403, -121.970), "TAM00": (27.976, -82.503),
    "VEG00": (36.091, -115.184), "WAS00": (38.908, -76.864),
}
TECHADO = ("dome", "closed")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS sedes(partido TEXT PRIMARY KEY, estadio TEXT, techo TEXT);
CREATE TABLE IF NOT EXISTS qb(partido TEXT, visto TEXT, datos TEXT, PRIMARY KEY(partido, visto));
CREATE TABLE IF NOT EXISTS bajas(partido TEXT, equipo TEXT, visto TEXT, datos TEXT, PRIMARY KEY(partido, equipo, visto));
CREATE TABLE IF NOT EXISTS clima(partido TEXT, visto TEXT, datos TEXT, PRIMARY KEY(partido, visto));
""" + "".join(
    "CREATE TRIGGER IF NOT EXISTS %s_no_cambia BEFORE UPDATE ON %s BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;\n"
    "CREATE TRIGGER IF NOT EXISTS %s_no_borra BEFORE DELETE ON %s BEGIN SELECT RAISE(ABORT, 'no se borra'); END;\n"
    % (t, t, t, t) for t in ("qb", "bajas", "clima"))


def proximos(db, ahora):
    """Partidos que aún no empiezan (con 3 minutos de margen) en los próximos días."""
    salida = []
    for pid, inicio, local, visita in db.execute("SELECT id,inicio,local,visita FROM partidos WHERE estado='pre'"):
        d = r.fecha(inicio)
        if d and ahora + timedelta(minutes=3) < d < ahora + timedelta(days=r.DIAS_ADELANTE):
            salida.append((pid, d, local, visita))
    return sorted(salida, key=lambda x: (x[1], x[0]))


def foto(db, tabla, llave, datos, ahora):
    """Guarda solo si cambió respecto a la última foto. Devuelve 1 si guardó."""
    texto = json.dumps(datos, sort_keys=True, ensure_ascii=False)
    donde = " AND ".join(k + "=?" for k in llave)
    ultima = db.execute("SELECT datos FROM %s WHERE %s ORDER BY visto DESC LIMIT 1" % (tabla, donde),
                        list(llave.values())).fetchone()
    if ultima and ultima[0] == texto:
        return 0
    valores = list(llave.values()) + [ahora.isoformat(timespec="seconds"), texto]
    return db.execute("INSERT OR IGNORE INTO %s(%s,visto,datos) VALUES(%s)" % (
        tabla, ",".join(llave), ",".join("?" * len(valores))), valores).rowcount


def guardar_sede_qb(db, filas, ahora):
    """Usa las filas que ya se bajaron de nflverse (estadio, techo y quarterbacks anunciados o esperados)."""
    db.executescript(ESQUEMA)
    vigentes = {x[0] for x in proximos(db, ahora)}
    for p, linea in filas:
        crudo = json.loads(linea["crudo"])
        if crudo.get("stadium_id"):
            db.execute("INSERT OR REPLACE INTO sedes VALUES(?,?,?)", (p["id"], crudo["stadium_id"], crudo.get("roof", "")))
        qbs = {"local": crudo.get("home_qb_name"), "visita": crudo.get("away_qb_name")}
        if p["id"] in vigentes and any(qbs.values()):
            foto(db, "qb", {"partido": p["id"]}, qbs, ahora)
    db.commit()


def leer_lesiones(datos):
    """{equipo: [[jugador, posición, estado]]}. Los 'Active' no son bajas."""
    salida = {}
    for equipo in datos.get("injuries") or []:
        for x in equipo.get("injuries") or []:
            try:
                atleta = x["athlete"]
                lista = salida.setdefault(atleta["team"]["abbreviation"], [])
                if x.get("status") and x["status"] != "Active":
                    lista.append([atleta["displayName"], (atleta.get("position") or {}).get("abbreviation", ""),
                                  x["status"]])
            except (KeyError, TypeError):
                continue
    return {k: sorted(v) for k, v in salida.items()}


def lesiones(db, consulta, ahora):
    equipos = leer_lesiones(consulta.pedir(LESIONES, guardar=False)[0])
    if not equipos:
        raise ValueError("la lista de lesionados llegó vacía o cambió de formato")
    vistos = 0
    for pid, _, local, visita in proximos(db, ahora):
        for eq in (local, visita):
            if eq in equipos:
                foto(db, "bajas", {"partido": pid, "equipo": eq}, equipos[eq], ahora)
                vistos += 1
    db.commit()
    return vistos


def resumen_clima(datos, inicio):
    """Las cuatro horas de partido a partir de la hora de inicio."""
    h = datos["hourly"]
    primera = inicio.strftime("%Y-%m-%dT%H:00")
    i = h["time"].index(primera)
    toma = lambda c: [v for v in h.get(c, [])[i:i + 4] if v is not None]
    viento = toma("wind_speed_10m")
    if not viento:
        raise ValueError("sin pronóstico de viento")
    temp, rafaga = toma("temperature_2m"), toma("wind_gusts_10m")
    lluvia, prob = toma("precipitation"), toma("precipitation_probability")
    return {"viento_mph": round(sum(viento) / len(viento), 1), "rafaga_mph": max(rafaga) if rafaga else None,
            "temp_f": temp[0] if temp else None, "lluvia_mm": round(sum(lluvia), 1) if lluvia else None,
            "prob_lluvia": max(prob) if prob else None}


def clima(db, consulta, ahora):
    """Devuelve (partidos con pronóstico, lista de problemas)."""
    hechos, errores, seguidos = 0, [], 0
    for pid, inicio, local, visita in proximos(db, ahora):
        sede = db.execute("SELECT estadio,techo FROM sedes WHERE partido=?", (pid,)).fetchone()
        if not sede or sede[1] in TECHADO:
            continue
        if sede[0] not in ESTADIOS:
            errores.append("sin coordenadas del estadio " + sede[0])
            continue
        lat, lon = ESTADIOS[sede[0]]
        url = CLIMA.format(lat=lat, lon=lon, a=inicio.date().isoformat(),
                           b=(inicio + timedelta(hours=4)).date().isoformat())
        try:
            x = resumen_clima(consulta.pedir(url, guardar=False)[0], inicio)
            x["techo"] = sede[1]  # vacío = techo que se puede abrir y aún no se sabe
            foto(db, "clima", {"partido": pid}, x, ahora)
            hechos, seguidos = hechos + 1, 0
        except Exception as e:
            errores.append("%s @ %s: %s" % (visita, local, str(e)[:80]))
            seguidos += 1
            if seguidos >= 3:
                break
    db.commit()
    return hechos, errores


def correr(raiz, consulta, ahora, hablar):
    """0 = bien, 2 = algo falló. Cada parte falla por separado."""
    db = r.abrir(raiz)
    db.executescript(ESQUEMA)
    errores, equipos, estadios = [], 0, 0
    try:
        equipos = lesiones(db, consulta, ahora)
    except Exception as e:
        errores.append("lesiones: " + str(e)[:100])
    try:
        estadios, otros = clima(db, consulta, ahora)
        errores += ["clima " + x for x in otros]
    except Exception as e:
        errores.append("clima: " + str(e)[:100])
    qbs = sum(bool(db.execute("SELECT 1 FROM qb WHERE partido=?", (x[0],)).fetchone()) for x in proximos(db, ahora))
    db.close()
    hablar("NFL: lesionados de %d equipos, quarterbacks de %d partidos, clima de %d partidos al aire libre."
           % (equipos, qbs, estadios))
    for e in errores[:3]:
        hablar("NFL aviso: " + e)
    return 2 if errores else 0
