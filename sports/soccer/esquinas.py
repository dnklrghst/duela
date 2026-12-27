"""Soccer S3: tiros de esquina esperados por equipo, liga por liga. Modelo propio; solo biblioteca estándar.

Cada fecha se proyecta SOLO con partidos de fechas anteriores.
  esquinas del local = promedio de local de la liga * exp(lo que saca el local + lo que concede la visita
                       + favorito * ventaja del local según el modelo de goles)
La visita es igual, con la ventaja en contra. Lo que saca cada equipo aprende de una mezcla de esquinas y tiros
totales. Las probabilidades salen de una binomial negativa (Poisson si no hace falta más dispersión); el total
tiene su propia dispersión porque no es la suma de dos conteos independientes.
"""
import math
from collections import deque

from sports.soccer import modelo as m

DESDE = "2012-07-01"
MAXIMO = 40
LINEAS_TOTAL = (7.5, 8.5, 9.5, 10.5, 11.5, 12.5)
LINEAS_EQUIPO = (2.5, 3.5, 4.5, 5.5, 6.5)
NIVEL_N = 100      # partidos recientes para ver si el modelo se está quedando corto o largo
NIVEL_MIN = 50     # sin tantos no se corrige


def cargar_partidos(db, liga, conf_goles):
    """Partidos con esquinas, cada uno con la ventaja que le daba el modelo de goles ANTES de jugarse."""
    todos = m.cargar_partidos(db, liga)
    ventaja = dict(zip(((p["fecha"], p["local"]) for p in todos), ventajas(todos, conf_goles)))
    columnas = ("fecha", "temporada", "local", "visita", "esquinas_local", "esquinas_visita", "tiros_local",
                "tiros_visita")
    salida = [dict(zip(columnas, f)) for f in db.execute(
        "SELECT %s FROM partidos WHERE liga=? AND fecha>=? AND esquinas_local IS NOT NULL "
        "AND esquinas_visita IS NOT NULL ORDER BY fecha, local" % ",".join(columnas), (liga, DESDE))]
    for p in salida:
        p["ventaja"] = ventaja.get((p["fecha"], p["local"]), 0.0)
    return salida


def ventajas(partidos, conf_goles):
    """Cuánto más favorito es el local que un local promedio, en log de goles esperados."""
    estado, salida = m.Estado(conf_goles), []
    for grupo in m.por_fecha(partidos):
        estado.avanzar(grupo[0]["temporada"], grupo[0]["fecha"])
        promedio = math.log(estado.casa.media() / max(estado.fuera.media(), 0.2))
        antes = [estado.esperados(p["local"], p["visita"], p["fecha"]) for p in grupo]
        for p, x in zip(grupo, antes):
            estado.actualizar(p, x)
            salida.append(math.log(x[0] / x[1]) - promedio)
    return salida


class Estado:
    def __init__(self, conf):
        self.c = conf
        self.ataque, self.defensa = {}, {}
        self.temporada, self.equipos, self.anteriores, self.fecha = None, set(), None, None
        n = conf.get("liga_n", m.LIGA_N)
        self.casa, self.fuera = m.Ventana(5.4, n), m.Ventana(4.4, n)
        self.tiros, self.esquinas_con_tiros = m.Ventana(12.0, n), m.Ventana(4.9, n)
        self.recientes, self.factor = deque(maxlen=NIVEL_N), 1.0  # (total real, total sin corregir)

    # mismos frenos que en goles: cambio de temporada, pausa larga y ascendidos
    def avanzar(self, temporada, fecha):
        m.Estado.avanzar(self, temporada, fecha)
        self.factor = 1.0
        if len(self.recientes) >= NIVEL_MIN and self.c.get("nivel", 0.0):
            real, dicho = map(sum, zip(*self.recientes))
            self.factor = (real / dicho) ** self.c["nivel"]

    _encoger = m.Estado._encoger
    es_nuevo = m.Estado.es_nuevo
    fuerza = m.Estado.fuerza

    def esperados(self, local, visita, ventaja=0.0):
        a_l, d_l = self.fuerza(local)
        a_v, d_v = self.fuerza(visita)
        f = self.c.get("favorito", 0.0) * ventaja
        x = self.casa.media() * math.exp(a_l + d_v + f) * self.factor
        y = self.fuera.media() * math.exp(a_v + d_l - f) * self.factor
        minimo = self.c.get("minimo", 1.0)  # las tarjetas usan un piso más bajo
        return min(12.0, max(minimo, x)), min(12.0, max(minimo, y))

    def actualizar(self, p, esperado):
        c, lados = self.c, (p["local"], p["visita"])
        real = (p["esquinas_local"], p["esquinas_visita"])
        tiros = (p["tiros_local"], p["tiros_visita"])
        hay_tiros = None not in tiros
        inicio = [self.fuerza(e) for e in lados]
        for i, e in enumerate(lados):
            if e not in self.equipos:
                self.ataque[e], self.defensa[e] = inicio[i]
                self.equipos.add(e)
        for i in (0, 1):
            y = real[i]
            if hay_tiros:
                por_tiro = self.esquinas_con_tiros.media() / max(self.tiros.media(), 1.0)
                y = c["peso_esquinas"] * real[i] + (1 - c["peso_esquinas"]) * tiros[i] * por_tiro
            paso = c["k"] * (y - esperado[i])
            self.ataque[lados[i]] += paso
            self.defensa[lados[1 - i]] += paso
        self.recientes.append((real[0] + real[1], (esperado[0] + esperado[1]) / self.factor))
        self.casa.sumar(real[0])
        self.fuera.sumar(real[1])
        if hay_tiros:
            for i in (0, 1):
                self.tiros.sumar(tiros[i])
                self.esquinas_con_tiros.sumar(real[i])
        self.fecha = p["fecha"]


def recorrer(partidos, conf):
    """([(esquinas esperadas local, visita) antes de cada partido], estado final)."""
    estado, salida = Estado(conf), []
    for grupo in m.por_fecha(partidos):
        estado.avanzar(grupo[0]["temporada"], grupo[0]["fecha"])
        antes = [estado.esperados(p["local"], p["visita"], p["ventaja"]) for p in grupo]
        for p, x in zip(grupo, antes):
            estado.actualizar(p, x)
        salida += antes
    return salida, estado


def referencias(partidos, equipo_n=38, minimo=1.0):
    """Promedio de la liga y promedio del equipo (lo que saca y concede), con lo anterior nada más."""
    salida, casa, fuera, equipos = [], m.Ventana(5.4, m.LIGA_N), m.Ventana(4.4, m.LIGA_N), {}

    def de(e):
        return equipos.setdefault(e, (m.Ventana(None, equipo_n), m.Ventana(None, equipo_n)))

    for grupo in m.por_fecha(partidos):
        for p in grupo:
            c, f = casa.media(), fuera.media()
            ventaja, todos = (c - f) / 2, (c + f) / 2
            (af_l, ac_l), (af_v, ac_v) = de(p["local"]), de(p["visita"])
            val = lambda v: v.media() if v.cola else todos
            salida.append({"liga": (c, f), "equipo": (max(minimo, (val(af_l) + val(ac_v)) / 2 + ventaja),
                                                      max(minimo, (val(af_v) + val(ac_l)) / 2 - ventaja))})
        for p in grupo:
            x = (p["esquinas_local"], p["esquinas_visita"])
            casa.sumar(x[0])
            fuera.sumar(x[1])
            for i, e in enumerate((p["local"], p["visita"])):
                de(e)[0].sumar(x[i])
                de(e)[1].sumar(x[1 - i])
    return salida


def distribucion(media, r=None):
    """Probabilidad de 0, 1, 2... esquinas. r = None es Poisson; r chico = más dispersión."""
    p = [math.exp(-media) if r is None else (r / (r + media)) ** r]
    for k in range(1, MAXIMO + 1):
        p.append(p[-1] * (media / k if r is None else (r + k - 1) / k * media / (r + media)))
    total = sum(p)
    return [v / total for v in p]


def linea(dist, x):
    """(más de x, exactamente x, menos de x). Sirve para cualquier línea, entera o con medio."""
    mas = sum(v for k, v in enumerate(dist) if k > x)
    igual = sum(v for k, v in enumerate(dist) if k == x)
    return mas, igual, max(0.0, 1 - mas - igual)


def pronosticar(db, liga, local, visita, fecha, par, conf_goles):
    """Para la página (S5): esperados y distribuciones de un partido que viene."""
    partidos = [p for p in cargar_partidos(db, liga, conf_goles) if p["fecha"] < fecha]
    goles = [p for p in m.cargar_partidos(db, liga) if p["fecha"] < fecha]
    if not partidos or not goles:
        return None
    temporada = max(p["temporada"] for p in partidos)
    _, g = m.recorrer(goles, conf_goles)
    g.avanzar(g.temporada, fecha)
    x, y = g.esperados(local, visita, fecha)
    ventaja = math.log(x / y) - math.log(g.casa.media() / max(g.fuera.media(), 0.2))
    _, estado = recorrer(partidos, par["modelo"])
    estado.avanzar(temporada, fecha)
    el, ev = estado.esperados(local, visita, ventaja)
    jugados = {e: sum(e in (p["local"], p["visita"]) for p in partidos) for e in (local, visita)}
    return {"local": el, "visita": ev, "total": el + ev, "partidos_equipo": jugados,
            "dist_local": distribucion(el, par["r_equipo"]), "dist_visita": distribucion(ev, par["r_equipo"]),
            "dist_total": distribucion(el + ev, par["r_total"])}
