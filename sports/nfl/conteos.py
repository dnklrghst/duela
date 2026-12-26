"""NFL: estimado de touchdowns, goles de campo, pérdidas de balón y capturas (sacks) por partido.

Datos: totales por equipo y partido de nflverse (un archivo chico por temporada). Para cada dato se combina lo que
suele hacer el equipo, lo que le suele permitir el rival y los puntos que se esperan (según Duela o según la línea).
Es un promedio esperado, no un resultado seguro. Ajuste 2017-2022, examen 2023-2025.

  python -m sports.nfl.conteos              baja lo que falte (lo llama Cargar_NFL.cmd)
  python -m sports.nfl.conteos --examen     repite el examen (lo llama Modelo_NFL.cmd)
  python -m sports.nfl.conteos --ajustar    vuelve a ajustar, examina y escribe el informe
"""
import csv
import gzip
import json
import math
import sys
from pathlib import Path

from core import util
from sports.nfl import historial as h, periodos, probabilidades as pr

URL = "https://github.com/nflverse/nflverse-data/releases/download/stats_team/stats_team_week_{}.csv.gz"
PARAMETROS = Path(__file__).with_name("parametros_conteos.json")
INFORME = Path(__file__).with_name("INFORME_CONTEOS.md")
PRIMERA = 2015
AJUSTE = tuple(range(2017, 2023))
EXAMEN = (2023, 2024, 2025)
DATOS = ("td", "fg", "perdidas", "capturas")
NOMBRES = {"td": "Touchdowns", "fg": "Goles de campo", "perdidas": "Pérdidas de balón", "capturas": "Capturas (sacks)"}
COLUMNAS_TD = ("passing_tds", "rushing_tds", "special_teams_tds", "def_tds", "fumble_recovery_tds")  # los de
# recepción son los mismos que los de pase: no se suman dos veces
COLUMNAS = COLUMNAS_TD + ("game_id", "team", "fg_made", "passing_interceptions", "fumbles_lost_total",
                          "sacks_suffered")
ESQUEMA = """
CREATE TABLE IF NOT EXISTS conteos(game_id TEXT, season INTEGER, team TEXT, td REAL, fg REAL, perdidas REAL,
    sufridas REAL, PRIMARY KEY(game_id, team));
CREATE TABLE IF NOT EXISTS conteos_cargas(season INTEGER PRIMARY KEY, completa INTEGER);
"""


def _num(x, columna):
    texto = x.get(columna)
    return 0.0 if texto in (None, "", "NA") else float(texto)


def cargar_temporada(db, anio, ruta):
    """Reemplaza la temporada en un solo paso. Devuelve cuántos renglones quedaron."""
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f, db:
        lector = csv.DictReader(f)
        faltan = [c for c in COLUMNAS if c not in (lector.fieldnames or [])]
        if faltan:
            raise ValueError("cambió el formato, faltan columnas: " + ", ".join(faltan[:5]))
        filas = [(x["game_id"], anio, h.EQUIPOS.get(x["team"], x["team"]), sum(_num(x, c) for c in COLUMNAS_TD),
                  _num(x, "fg_made"), _num(x, "passing_interceptions") + _num(x, "fumbles_lost_total"),
                  _num(x, "sacks_suffered")) for x in lector]
        if not filas:
            raise ValueError("el archivo llegó vacío")
        db.execute("DELETE FROM conteos WHERE season=?", (anio,))
        db.executemany("INSERT OR REPLACE INTO conteos VALUES(?,?,?,?,?,?,?)", filas)
    return len(filas)


def cargar(raiz, ahora, hablar=util.hablar, bajar=h.bajar_archivo):
    """0 = todo cargado; 1 = algo quedó pendiente."""
    db = h.abrir(raiz)
    pendientes = 0
    try:
        db.executescript(ESQUEMA)
        actual = h.temporada_actual(ahora)
        for anio in range(PRIMERA, actual + 1):
            ya = db.execute("SELECT completa FROM conteos_cargas WHERE season=?", (anio,)).fetchone()
            if anio < actual and ya and ya[0]:
                continue
            ruta = Path(raiz) / "datos" / ("nfl_equipos_%d.csv.gz" % anio)
            try:
                bajar(URL.format(anio), ruta)
                n = cargar_temporada(db, anio, ruta)
                with db:
                    db.execute("INSERT OR REPLACE INTO conteos_cargas VALUES(?,?)", (anio, int(anio < actual)))
                hablar("Totales por equipo %d: %d renglones." % (anio, n))
            except Exception as e:
                pendientes += 1
                hablar("Totales por equipo %d: no se pudo (%s)." % (anio, str(e)[:120]))
            finally:
                if ruta.exists():
                    ruta.unlink()
    finally:
        db.close()
    return 1 if pendientes else 0


# ---------- forma de cada equipo ----------

def jugados(db):
    """Partidos con totales, en orden: (game_id, temporada, local, visita, {dato: (del local, de la visita)})."""
    db.executescript(ESQUEMA)
    filas = {}
    for g, team, td, fg, perdidas, sufridas in db.execute("SELECT game_id,team,td,fg,perdidas,sufridas FROM conteos"):
        filas.setdefault(g, {})[team] = (td, fg, perdidas, sufridas)
    salida = []
    for g, temporada, local, visita in db.execute(
            "SELECT game_id,season,home_team,away_team FROM partidos ORDER BY gameday,game_id"):
        x = filas.get(g, {})
        if local not in x or visita not in x:
            continue
        a, b = x[local], x[visita]
        # las capturas de un equipo son las que sufrió el otro
        salida.append((g, temporada, local, visita, {"td": (a[0], b[0]), "fg": (a[1], b[1]),
                                                     "perdidas": (a[2], b[2]), "capturas": (b[3], a[3])}))
    return salida


class Forma:
    """Promedios que dan más peso a lo reciente: lo que hace cada equipo y lo que hacen contra él."""

    def __init__(self, peso, resto):
        self.peso, self.resto, self.temporada = peso, resto, None
        self.liga, self.hace, self.permite, self.simple = {}, {}, {}, {}

    def nueva(self, temporada):
        if temporada != self.temporada:
            for tabla in (self.hace, self.permite):
                for k, v in tabla.items():
                    tabla[k] = v * self.resto  # parte de lo del año pasado se olvida (diferencia con la liga)
            self.temporada = temporada

    def rasgos(self, dato, equipo, rival):
        return self.hace.get((dato, equipo), 0.0), self.permite.get((dato, rival), 0.0)

    def sumar(self, local, visita, x):
        for dato, par in x.items():
            liga = self.liga.get(dato, sum(par) / 2)
            for i, (equipo, rival) in enumerate(((local, visita), (visita, local))):
                desvio = par[i] - liga
                for tabla, k in ((self.hace, (dato, equipo)), (self.permite, (dato, rival))):
                    tabla[k] = (1 - self.peso) * tabla.get(k, 0.0) + self.peso * desvio
                self.simple[dato, equipo] = (self.simple.get((dato, equipo), []) + [par[i]])[-16:]
            self.liga[dato] = 0.995 * liga + 0.005 * sum(par) / 2  # la liga cambia con los años


def recorrer(lista, peso, resto):
    """Para cada partido, lo que se sabía antes de jugarlo. Devuelve (renglones, Forma al final)."""
    forma, salida = Forma(peso, resto), []
    for g, temporada, local, visita, x in lista:
        forma.nueva(temporada)
        for dato, par in x.items():
            forma.liga.setdefault(dato, sum(par) / 2)  # solo pasa en el primer partido del historial
        antes = {}
        for dato in DATOS:
            lados = ((local, visita), (visita, local))
            antes[dato] = {
                "rasgos": [forma.rasgos(dato, e, r) for e, r in lados],
                "liga": forma.liga.get(dato),
                "simple": [sum(v) / len(v) if v else None for v in
                           (forma.simple.get((dato, e)) for e, _ in lados)],
            }
        salida.append((g, temporada, antes, x))
        forma.sumar(local, visita, x)
    return salida, forma


# ---------- la cuenta ----------

def variables(centro_m, centro_t, lado, rasgos):
    """lado 0 = local, 1 = visita. centro_m: ventaja esperada del local; centro_t: total esperado."""
    margen = centro_m if lado == 0 else -centro_m
    return [1.0, (centro_t + margen) / 2, margen, rasgos[0], rasgos[1]]


def resolver(x, y):
    """Mínimos cuadrados."""
    n = len(x[0])
    a = [[sum(f[i] * f[j] for f in x) + (1e-6 if i == j else 0) for j in range(n)] + [
        sum(f[i] * v for f, v in zip(x, y))] for i in range(n)]
    for i in range(n):
        for k in range(i + 1, n):
            factor = a[k][i] / a[i][i]
            a[k] = [u - factor * v for u, v in zip(a[k], a[i])]
    b = [0.0] * n
    for i in range(n - 1, -1, -1):
        b[i] = (a[i][n] - sum(a[i][j] * b[j] for j in range(i + 1, n))) / a[i][i]
    return b


def esperado(coef, v, liga):
    """Promedio de la liga en esos días más lo que cambian los puntos esperados y la forma de los equipos."""
    return max(0.05, liga + sum(c * x for c, x in zip(coef, v)))


def reparto(media, dispersion, tope=40):
    """Probabilidad de 0, 1, 2... con ese promedio. dispersion = varianza / promedio."""
    if dispersion < 0.99:  # binomial: menos variable que Poisson
        p = 1 - dispersion
        n = media / p
        s = [(1 - p) ** n]
        for k in range(tope):
            s.append(s[-1] * max(n - k, 0) / (k + 1) * p / (1 - p))
    elif dispersion > 1.01:  # binomial negativa: más variable
        r = media / (dispersion - 1)
        q = media / (media + r)
        s = [(1 - q) ** r]
        for k in range(tope):
            s.append(s[-1] * q * (k + r) / (k + 1))
    else:
        s = [math.exp(-media)]
        for k in range(tope):
            s.append(s[-1] * media / (k + 1))
    total = sum(s)
    return [p / total for p in s]


def mas_de(media, dispersion, linea):
    return sum(p for k, p in enumerate(reparto(media, dispersion)) if k > linea)


def linea_de(media):
    """La línea de medio punto en la que cae el promedio."""
    return math.floor(media) + 0.5


# ---------- ajuste y examen ----------

def unir(renglones, centros, temporadas):
    return [(antes, x, centros[g]) for g, t, antes, x in renglones if t in temporadas and g in centros]


def ajustar_con(juntos, fuente, dato):
    xs, ys = [], []
    for antes, x, centros in juntos:
        for lado in (0, 1):
            xs.append(variables(*centros[fuente], lado, antes[dato]["rasgos"][lado]))
            ys.append(x[dato][lado] - antes[dato]["liga"])
    return resolver(xs, ys)


def error(juntos, fuente, dato, coef):
    s = sum((esperado(coef, variables(*c[fuente], lado, a[dato]["rasgos"][lado]), a[dato]["liga"]) - x[dato][lado]) ** 2
            for a, x, c in juntos for lado in (0, 1))
    return s / (2 * len(juntos))


def ajustar(lista, centros):
    opciones = []
    for peso in (0.03, 0.06, 0.1, 0.15):
        for resto in (0.3, 0.6, 0.9):
            juntos = unir(recorrer(lista, peso, resto)[0], centros, AJUSTE)
            total = 0.0
            for dato in DATOS:
                total += error(juntos, "linea", dato, ajustar_con(juntos, "linea", dato))
            opciones.append((total, peso, resto))
    _, peso, resto = min(opciones)
    juntos = unir(recorrer(lista, peso, resto)[0], centros, AJUSTE)
    par = {"peso": peso, "resto": resto, "coef": {}, "dispersion": {}}
    for fuente in periodos.FUENTES:
        par["coef"][fuente] = {d: [round(v, 6) for v in ajustar_con(juntos, fuente, d)] for d in DATOS}
    for dato in DATOS:
        coef = par["coef"]["linea"][dato]
        cuadrados = medias = 0.0
        for antes, x, c in juntos:
            mu = sum(esperado(coef, variables(*c["linea"], lado, antes[dato]["rasgos"][lado]), antes[dato]["liga"])
                     for lado in (0, 1))
            cuadrados += (sum(x[dato]) - mu) ** 2
            medias += mu
        par["dispersion"][dato] = round(cuadrados / medias, 4)
    return par


def examinar(lista, centros, par):
    juntos = unir(recorrer(lista, par["peso"], par["resto"])[0], centros, EXAMEN)
    salida = {}
    for dato in DATOS:
        for fuente in periodos.FUENTES:
            coef = par["coef"][fuente][dato]
            e, liga, simple, bandas = [], [], [], {}
            for antes, x, c in juntos:
                a = antes[dato]
                mu = [esperado(coef, variables(*c[fuente], lado, a["rasgos"][lado]), a["liga"]) for lado in (0, 1)]
                real = sum(x[dato])
                e.append(abs(sum(mu) - real))
                liga.append(abs(2 * a["liga"] - real))
                simple.append(abs(sum(a["simple"]) - real))
                li = linea_de(sum(mu))
                for corr in (-1, 0, 1):
                    if li + corr < 0:
                        continue
                    p, paso = mas_de(sum(mu), par["dispersion"][dato], li + corr), real > li + corr
                    if p < 0.5:
                        p, paso = 1 - p, not paso
                    b = bandas.setdefault(int(min(p, 0.999) * 10) * 10, [0, 0.0, 0])
                    b[0], b[1], b[2] = b[0] + 1, b[1] + p, b[2] + paso
            mejora = [r - v for r, v in zip(liga, e)]
            salida.setdefault(dato, {})[fuente] = {
                "n": len(juntos), "error": sum(e) / len(e), "liga": sum(liga) / len(liga),
                "simple": sum(simple) / len(simple), "ic": periodos.intervalo(mejora),
                "bandas": {k: (n, d / n, p / n) for k, (n, d, p) in sorted(bandas.items())}}
    return salida


def informe(r):
    t = ["# TDs, goles de campo, pérdidas y capturas NFL: examen 2023-2025", "",
         "Ajuste 2017-2022. Error = diferencia promedio entre lo estimado y lo que pasó en el partido completo",
         "(los dos equipos, con tiempo extra). Menos es mejor. No hay líneas históricas: esto **no** mide ventaja.", "",
         "| Dato | Según | Duela | Promedio de liga | Promedio de los dos equipos | Mejora vs liga (IC90) |",
         "|---|---|---|---|---|---|"]
    for dato, x in r.items():
        for f, d in x.items():
            t.append("| %s | %s | %.3f | %.3f | %.3f | %+.3f a %+.3f |" % (
                NOMBRES[dato], "línea" if f == "linea" else "Duela", d["error"], d["liga"], d["simple"], *d["ic"]))
    t += ["", "## «Más de / menos de» del total: dicho → pasó (casos), desde Duela", ""]
    for dato, x in r.items():
        t.append("- %s: %s" % (NOMBRES[dato], "; ".join(
            "%.0f%% → %.0f%% (%d)" % (100 * d, 100 * p, n) for n, d, p in x["duela"]["bandas"].values())))
    return "\n".join(t) + "\n"


def datos_de_examen(db, prob_par):
    """(partidos con totales, {game_id: {fuente: (margen, total)}})."""
    lista = jugados(db)
    temporadas = set(AJUSTE + EXAMEN)
    centros = {c["id"]: c["centros"] for c in periodos.casos(db, prob_par, temporadas)}
    return lista, centros


# ---------- lo que va a la página ----------

def para_pagina(db, par, juegos):
    """{partido: {fuente: {dato: {local, visita, total, linea, mas}}}} para los partidos por jugarse."""
    lista = jugados(db)
    if len(lista) < 1000:
        raise ValueError("faltan los totales por equipo: corre Cargar_NFL.cmd")
    forma = recorrer(lista, par["peso"], par["resto"])[1]
    ultima = forma.temporada
    salida = {}
    for j in juegos:
        forma.nueva(h.temporada_actual(j["inicio"]))
        centros = {"duela": (j["margen"], j["total_duela"])}
        if j["linea"]:
            centros["linea"] = (-j["linea"]["spread_local"], j["linea"]["total"])
        x = {}
        for fuente, (cm, ct) in centros.items():
            x[fuente] = {}
            for dato in DATOS:
                mu = [esperado(par["coef"][fuente][dato], variables(cm, ct, lado, forma.rasgos(dato, e, r)), forma.liga[dato])
                      for lado, (e, r) in enumerate(((j["local"], j["visita"]), (j["visita"], j["local"])))]
                li = linea_de(sum(mu))
                x[fuente][dato] = {"local": round(mu[0], 1), "visita": round(mu[1], 1), "total": round(sum(mu), 1),
                                   "linea": li, "mas": round(mas_de(sum(mu), par["dispersion"][dato], li), 3)}
        salida[j["id"]] = x
    return salida


def principal(argumentos, raiz=util.RAIZ):
    if not {"--ajustar", "--examen"} & set(argumentos):
        return cargar(raiz, util.ahora_utc())
    prob_par = json.loads(pr.PARAMETROS.read_text(encoding="utf-8"))
    db = h.abrir(raiz)
    try:
        lista, centros = datos_de_examen(db, prob_par)
    finally:
        db.close()
    if sum(1 for x in lista if x[1] in EXAMEN) < 700:
        util.hablar("Faltan datos. Corre primero Cargar_NFL.cmd.")
        return 1
    if "--ajustar" in argumentos:
        par = ajustar(lista, centros)
        util.guardar_json(PARAMETROS, par)
    else:
        par = json.loads(PARAMETROS.read_text(encoding="utf-8"))
    texto = informe(examinar(lista, centros, par))
    INFORME.write_text(texto, encoding="utf-8")
    util.hablar(texto)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
