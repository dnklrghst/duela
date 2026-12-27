"""Lectura de ESPN para soccer (no es un servicio oficial).

NO COMPROBADO contra la fuente real: estaba bloqueada donde se programó. Lo que no venga en el formato esperado
se queda vacío; nunca se rellena.
"""
import json

from sports.nfl.recolector import momio, numero

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/"
ESTADISTICAS = {"wonCorners": "esquinas", "totalShots": "tiros", "shotsOnTarget": "puerta",
                "foulsCommitted": "faltas"}
CASAS = ("provider", "links", "link", "logos", "logo")  # no se guardan nombres de casas


def tablero(liga, mes):
    """Un mes completo. Desde sep 2026 ESPN rechaza con error 400 los rangos AAAAMMDD-AAAAMMDD.
    Sin 'limit' corta la lista en 100 partidos sin avisar."""
    return "%s%s/scoreboard?limit=500&dates=%s" % (BASE, liga, mes.strftime("%Y%m"))


def resumen_url(liga, partido):
    return "%s%s/summary?event=%s" % (BASE, liga, partido)


def eventos(datos):
    """[(evento, competencia, {home/away: competidor}, estado, terminado)]. Un evento raro se salta."""
    salida = []
    for ev in datos.get("events") or []:
        try:
            comp = ev["competitions"][0]
            lados = {c["homeAway"]: c for c in comp["competitors"]}
            estado = (ev.get("status") or comp["status"])["type"]
            lados["home"]["team"]["displayName"], lados["away"]["team"]["displayName"], ev["id"], ev["date"]
            salida.append((ev, comp, lados, estado.get("state", "pre"), bool(estado.get("completed"))))
        except (KeyError, IndexError, TypeError, AttributeError):
            continue
    return salida


def entero(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def leer_resultados(datos):
    """Partidos terminados. El marcador es el de 90 minutos: se descartan prórroga y penales."""
    salida = []
    for ev, comp, lados, _, final in eventos(datos):
        estado = str((ev.get("status") or comp.get("status") or {}).get("type", {}).get("name", ""))
        if not final or "PEN" in estado or "AET" in estado or "EXTRA" in estado:
            continue
        d = {}
        for lado, nombre in (("home", "local"), ("away", "visita")):
            c = lados[lado]
            d["goles_" + nombre] = entero(c.get("score"))
            for x in c.get("statistics") or []:
                campo = ESTADISTICAS.get(x.get("name"))
                if campo:
                    d["%s_%s" % (campo, nombre)] = entero(x.get("displayValue"))
            periodos = c.get("linescores") or []
            if len(periodos) == 2:
                d["ht_" + nombre] = entero(periodos[0].get("value", periodos[0].get("displayValue")))
        if d["goles_local"] is None or d["goles_visita"] is None:
            continue
        salida.append({"fecha": str(ev["date"])[:10], "local": lados["home"]["team"]["displayName"],
                       "visita": lados["away"]["team"]["displayName"], "datos": d})
    return salida


def sin_casas(x):
    if isinstance(x, dict):
        return {k: sin_casas(v) for k, v in x.items() if k not in CASAS}
    return [sin_casas(v) for v in x] if isinstance(x, list) else x


def leer_linea(odds):
    """Línea de soccer en formato americano. None si no trae ni un número."""
    if not isinstance(odds, dict):
        return None

    def toma(*ruta):
        x = odds
        for k in ruta:
            x = x.get(k) if isinstance(x, dict) else None
        return x

    def primero(*valores):
        return next((v for v in valores if v is not None), None)

    def precio(mercado, lado, *otra):
        return primero(momio(toma(mercado, lado, "close", "odds")), momio(toma(*otra)) if otra else None)

    linea = {
        "handicap_local": primero(numero(toma("pointSpread", "home", "close", "line")), numero(toma("spread"))),
        "precio_handicap_local": precio("pointSpread", "home", "homeTeamOdds", "spreadOdds"),
        "precio_handicap_visita": precio("pointSpread", "away", "awayTeamOdds", "spreadOdds"),
        "total": primero(numero(toma("total", "over", "close", "line")), numero(toma("overUnder"))),
        "precio_over": precio("total", "over", "overOdds"),
        "precio_under": precio("total", "under", "underOdds"),
        "ml_local": precio("moneyline", "home", "homeTeamOdds", "moneyLine"),
        "ml_empate": precio("moneyline", "draw", "drawOdds", "moneyLine"),
        "ml_visita": precio("moneyline", "away", "awayTeamOdds", "moneyLine"),
    }
    if all(v is None for v in linea.values()):
        return None
    linea["crudo"] = json.dumps(sin_casas(odds), sort_keys=True)
    return linea


def primera_linea(lista):
    for odds in lista or []:
        linea = leer_linea(odds)
        if linea:
            return linea
    return None


def leer_alineaciones(resumen):
    """{nombre de equipo: {'titulares': [...], 'banca': [...]}} solo si ya hay titulares publicados."""
    salida = {}
    for r in resumen.get("rosters") or []:
        try:
            titulares, banca = [], []
            for x in r["roster"]:
                fila = [x["athlete"]["displayName"], (x.get("position") or {}).get("abbreviation", "")]
                (titulares if x.get("starter") else banca).append(fila)
            if titulares:
                salida[r["team"]["displayName"]] = {"titulares": titulares, "banca": banca}
        except (KeyError, TypeError, AttributeError):
            continue
    return salida


def leer_bajas(resumen):
    """{nombre de equipo: [[jugador, estado]]}. ESPN casi nunca lo manda en soccer."""
    salida = {}
    for equipo in resumen.get("injuries") or []:
        try:
            lista = sorted([x["athlete"]["displayName"], x.get("status") or ""]
                           for x in equipo["injuries"] if x.get("status") != "Active")
            if lista:
                salida[equipo["team"]["displayName"]] = lista
        except (KeyError, TypeError, AttributeError):
            continue
    return salida
