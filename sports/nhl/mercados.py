"""NHL H3: de los goles esperados a la probabilidad de cada marcador y de cada mercado.

Poisson solo se queda corto en empates y en diferencias de 3 goles, y se pasa en diferencias de 1 (la portería
vacía convierte unos en otros). Por eso cada casilla se corrige según la diferencia de goles.
Se respeta lo decidido en H2: el total sale del promedio de los equipos, el ganador del Elo y la diferencia del modelo.

Puck line, total y goles por equipo del PARTIDO incluyen prórroga y penales (penales = 1 gol para el ganador).
El "tres vías" y los periodos son solo el tiempo regular.
"""
import math

from sports.nhl import historial, modelo as m

GOLES = 13          # 0 a 12 en el partido
GOLES_PERIODO = 9   # 0 a 8 en un periodo
REPARTO_N = 2000    # partidos recientes para saber qué parte de los goles cae en cada periodo

LINEAS_TOTAL, LINEAS_EQUIPO = (5.5, 6.5), (2.5, 3.5)
TOTAL_PERIODO, EQUIPO_PERIODO = (0.5, 1.5, 2.5), (0.5, 1.5)


# ---------------------------------------------------------------- tablas de marcadores
def poisson(media, n):
    p = [math.exp(-media)]
    for k in range(1, n):
        p.append(p[-1] * media / k)
    return p


def matriz(media_local, media_visita, factores, n):
    """t[i][j] = probabilidad de que el local meta i y la visita j."""
    a, b, tope = poisson(media_local, n), poisson(media_visita, n), len(factores) - 1
    t = [[a[i] * b[j] * factores[min(abs(i - j), tope)] for j in range(n)] for i in range(n)]
    suma = sum(map(sum, t))
    return [[x / suma for x in fila] for fila in t]


def esperados(t):
    local = visita = 0.0
    for i, fila in enumerate(t):
        for j, x in enumerate(fila):
            local += i * x
            visita += j * x
    return local, visita


def con_medias(media_local, media_visita, factores, n=GOLES):
    """Tabla corregida cuyos goles esperados siguen siendo los pedidos."""
    a, b = media_local, media_visita
    for _ in range(8):
        t = matriz(a, b, factores, n)
        x, y = esperados(t)
        if abs(x - media_local) < 1e-4 and abs(y - media_visita) < 1e-4:
            break
        a, b = a * media_local / x, b * media_visita / y
    return t


def resultado(t):
    """(gana local, empate, gana visita)."""
    g = e = p = 0.0
    for i, fila in enumerate(t):
        for j, x in enumerate(fila):
            if i > j:
                g += x
            elif i == j:
                e += x
            else:
                p += x
    return g, e, p


def con_ganador(t, prob_local, extra_local):
    """Reparte de nuevo las victorias para que ganar (con prórroga) coincida con prob_local."""
    g, e, p = resultado(t)
    nuevo = min(max(prob_local - e * extra_local, 0.02), 0.98 - e)
    a, b = nuevo / g, (1 - e - nuevo) / p
    return [[x * (a if i > j else b if i < j else 1) for j, x in enumerate(fila)] for i, fila in enumerate(t)]


def con_prorroga(t, extra_local):
    """Marcador final: cada empate termina con un gol más de alguno."""
    n = len(t)
    f = [[0.0] * (n + 1) for _ in range(n + 1)]
    for i in range(n):
        for j in range(n):
            if i != j:
                f[i][j] += t[i][j]
        f[i + 1][i] += t[i][i] * extra_local
        f[i][i + 1] += t[i][i] * (1 - extra_local)
    return f


# ---------------------------------------------------------------- un partido
def partido(entrada, factores):
    """entrada: total (final), dif (60 min), gana (con prórroga), extra_local y reparto por periodo."""
    total, extra = entrada["total"], entrada["extra_local"]
    regular = total - 0.22
    for _ in range(3):
        local = max(0.8, (regular + entrada["dif"]) / 2)
        visita = max(0.8, (regular - entrada["dif"]) / 2)
        reg = con_medias(local, visita, factores["partido"])
        if entrada.get("gana") is not None:
            reg = con_ganador(reg, entrada["gana"], extra)
        fin = con_prorroga(reg, extra)
        falta = total - sum(esperados(fin))
        if abs(falta) < 0.005:
            break
        regular += falta
    local, visita = esperados(reg)
    periodos = [con_medias(local * entrada["reparto"][0][n], visita * entrada["reparto"][1][n],
                           factores["periodos"][n], GOLES_PERIODO) for n in range(3)]
    return {"reg": reg, "final": fin, "periodos": periodos}


def _mas_de(t, linea, que):
    s = sum(x for i, fila in enumerate(t) for j, x in enumerate(fila) if que(i, j) > linea)
    return (s, 1 - s)


def _mercados(t, prefijo, totales, equipos):
    salida = {prefijo + "puck_local_-1.5": _mas_de(t, 1.5, lambda i, j: i - j),
              prefijo + "puck_visita_-1.5": _mas_de(t, 1.5, lambda i, j: j - i)}
    for x in totales:
        salida["%stotal_%s" % (prefijo, x)] = _mas_de(t, x, lambda i, j: i + j)
    for x in equipos:
        salida["%slocal_%s" % (prefijo, x)] = _mas_de(t, x, lambda i, j: i)
        salida["%svisita_%s" % (prefijo, x)] = _mas_de(t, x, lambda i, j: j)
    return salida


def probabilidades(d):
    """{mercado: (opciones)}. Dos opciones = (sí, no); tres = (local, empate, visita)."""
    ml = resultado(d["final"])
    salida = {"moneyline": (ml[0], ml[2]), "tres_vias": resultado(d["reg"])}
    salida.update(_mercados(d["final"], "", LINEAS_TOTAL, LINEAS_EQUIPO))
    for n, t in enumerate(d["periodos"], 1):
        pre = "p%d_" % n
        salida[pre + "tres_vias"] = resultado(t)
        salida.update(_mercados(t, pre, TOTAL_PERIODO, EQUIPO_PERIODO))
    return salida


def _cual(a, b):
    return 0 if a > b else 1 if a == b else 2


def pasado(p):
    """{mercado: índice de la opción que sí salió} para un partido terminado."""
    salida = {"moneyline": 0 if p["marcador"][0] > p["marcador"][1] else 1, "tres_vias": _cual(*p["reg"])}

    def lineas(marca, prefijo, totales, equipos):
        l, v = marca
        salida[prefijo + "puck_local_-1.5"] = int(not l - v > 1.5)
        salida[prefijo + "puck_visita_-1.5"] = int(not v - l > 1.5)
        for x in totales:
            salida["%stotal_%s" % (prefijo, x)] = int(not l + v > x)
        for x in equipos:
            salida["%slocal_%s" % (prefijo, x)] = int(not l > x)
            salida["%svisita_%s" % (prefijo, x)] = int(not v > x)

    lineas(p["marcador"], "", LINEAS_TOTAL, LINEAS_EQUIPO)
    for n in (1, 2, 3):
        marca = p["periodos"][n]
        salida["p%d_tres_vias" % n] = _cual(*marca)
        lineas(marca, "p%d_" % n, TOTAL_PERIODO, EQUIPO_PERIODO)
    return salida


# ---------------------------------------------------------------- lo que se sabe antes de cada partido
def repartos(partidos):
    """{game_id: (partes del local por periodo, partes de la visita)} con partidos de fechas anteriores."""
    ventanas = [[m.Ventana(x, REPARTO_N) for x in (0.8, 1.0, 1.0)] for _ in (0, 1)]
    salida = {}
    for grupo in m.por_fecha(partidos):
        partes = []
        for lado in ventanas:
            suma = sum(v.media() for v in lado)
            partes.append(tuple(v.media() / suma for v in lado))
        for p in grupo:
            salida[p["id"]] = tuple(partes)
        for p in grupo:
            for i in (0, 1):
                for n in range(3):
                    ventanas[i][n].sumar(p["periodos"][n + 1][i])
    return salida


def entradas(partidos, par):
    """{game_id: entrada para partido()}, todo calculado solo con lo anterior."""
    pron = m.recorrer(partidos, par["modelo"])[0]
    ref, elo, rep = m.referencias(partidos), m.elo(partidos, par["elo"]), repartos(partidos)
    c0, c1 = par["curva_elo"]
    salida = {}
    for p in partidos:
        x = pron[p["id"]]
        salida[p["id"]] = {"total": sum(ref[p["id"]]["equipo"]["final"]), "dif": x["reg"][0] - x["reg"][1],
                           "gana": m.logistica(c0 + c1 * elo[p["id"]]), "extra_local": x["extra_local"],
                           "reparto": rep[p["id"]]}
    return salida


def pronosticar(partidos, par, ajustes, local, visita, fecha, porteros=(None, None)):
    """Para H4: todos los mercados de un partido que aún no se juega.
    Un mercado que no le ganó a la frecuencia de la liga sale con activo=False y con esa frecuencia."""
    previos = [p for p in partidos if p["fecha"] < fecha]
    nuevo = {"id": "nuevo", "season": historial.temporada_actual(m.date.fromisoformat(fecha)), "fecha": fecha,
             "local": local, "visita": visita, "titular": list(porteros), "porteros": [], "tiros": None,
             "vacia": (0, 0), "final": "REG", "marcador": (0, 0), "reg": (0, 0),
             "periodos": {1: (0, 0), 2: (0, 0), 3: (0, 0)}}
    d = partido(entradas(previos + [nuevo], par)["nuevo"], ajustes["factores"])
    mercados = {}
    for nombre, probs in probabilidades(d).items():
        activo = ajustes["usar"].get(nombre) == "Modelo"
        liga = ajustes["liga"][nombre]
        mercados[nombre] = {"prob": probs if activo else tuple(liga), "activo": activo}
    return {"mercados": mercados, "esperados": esperados(d["final"]),
            "periodos": [esperados(t) for t in d["periodos"]]}
