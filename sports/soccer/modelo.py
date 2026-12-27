"""Soccer S2: goles esperados por equipo, liga por liga. Solo biblioteca estándar.

Cada fecha se proyecta SOLO con partidos de fechas anteriores.
  goles del local  = promedio de local de la liga  * exp(ataque del local + defensa de la visita + ajustes)
  goles de visita  = promedio de visita de la liga * exp(ataque de la visita + defensa del local + ajustes)
Ataque y defensa aprenden de una mezcla de goles y tiros a puerta (donde los hay). El marcador sale de dos
Poisson con la corrección de marcadores bajos de Dixon-Coles.
"""
import math
from collections import deque
from datetime import date

from sports.soccer.ligas import LIGAS

LIGA_N = 600       # partidos recientes para los promedios de la liga
EQUIPO_N = 38      # partidos recientes para la referencia "promedio del equipo"
PAUSA_DIAS = 35    # tanto tiempo sin partidos en la liga = otro torneo
DESCANSO_CORTO = 3  # días (solo se conocen los partidos de liga: no ve copas ni torneos internacionales)
MAX_GOLES = 10


def cargar_partidos(db, liga):
    """Partidos con marcador, en orden de fecha."""
    columnas = ("fecha", "temporada", "local", "visita", "goles_local", "goles_visita", "puerta_local",
                "puerta_visita", "momio_local", "momio_empate", "momio_visita", "momio_over25", "momio_under25")
    return [dict(zip(columnas, f)) for f in db.execute(
        "SELECT %s FROM partidos WHERE liga=? AND goles_local IS NOT NULL AND goles_visita IS NOT NULL "
        "ORDER BY fecha, local" % ",".join(columnas), (liga,))]


class Ventana:
    """Promedio de los últimos n valores; mientras no haya ninguno devuelve el inicial."""

    def __init__(self, inicial, n):
        self.cola, self.suma, self.n, self.inicial = deque(), 0.0, n, inicial

    def sumar(self, x):
        self.cola.append(x)
        self.suma += x
        if len(self.cola) > self.n:
            self.suma -= self.cola.popleft()

    def media(self):
        return self.suma / len(self.cola) if self.cola else self.inicial


def por_fecha(partidos):
    grupo = []
    for p in partidos:
        if grupo and p["fecha"] != grupo[0]["fecha"]:
            yield grupo
            grupo = []
        grupo.append(p)
    if grupo:
        yield grupo


def equipos_por_temporada(partidos):
    salida = {}
    for p in partidos:
        salida.setdefault(p["temporada"], set()).update((p["local"], p["visita"]))
    return salida


class Estado:
    """Lo que el modelo sabe de UNA liga hasta un momento dado."""

    def __init__(self, conf):
        self.c = conf
        self.ataque, self.defensa, self.ultimo, self.jugados = {}, {}, {}, {}
        self.temporada, self.equipos, self.anteriores, self.fecha = None, set(), None, None
        self.casa, self.fuera = Ventana(1.5, LIGA_N), Ventana(1.15, LIGA_N)
        self.tiros, self.goles_con_tiros = Ventana(4.5, LIGA_N), Ventana(1.33, LIGA_N)

    def _encoger(self, factor):
        self.ataque = {k: v * factor for k, v in self.ataque.items()}
        self.defensa = {k: v * factor for k, v in self.defensa.items()}

    def avanzar(self, temporada, fecha):
        """Se llama antes de cada fecha: frenos al cambiar de temporada o después de una pausa larga."""
        if temporada != self.temporada:
            if self.temporada is not None:
                self.anteriores = self.equipos
                self._encoger(self.c["arrastre"])
            self.temporada, self.equipos = temporada, set()
        elif self.fecha and (date.fromisoformat(fecha) - date.fromisoformat(self.fecha)).days > PAUSA_DIAS:
            self._encoger(self.c["pausa"])

    def es_nuevo(self, equipo):
        """No estaba en esta liga la temporada anterior (ascendido)."""
        return self.anteriores is not None and equipo not in self.anteriores

    def fuerza(self, equipo):
        """(ataque, defensa) antes del partido. Defensa positiva = recibe MÁS goles."""
        if self.es_nuevo(equipo) and equipo not in self.equipos:
            return self.c.get("asc_ataque", 0.0), self.c.get("asc_defensa", 0.0)
        return self.ataque.get(equipo, 0.0), self.defensa.get(equipo, 0.0)

    def corto(self, equipo, fecha):
        u = self.ultimo.get(equipo)
        return 1 if u and (date.fromisoformat(fecha) - date.fromisoformat(u)).days <= DESCANSO_CORTO else 0

    def esperados(self, local, visita, fecha):
        a_l, d_l = self.fuerza(local)
        a_v, d_v = self.fuerza(visita)
        cl, cv = self.corto(local, fecha), self.corto(visita, fecha)
        atk, dfn = self.c.get("desc_ataque", 0.0), self.c.get("desc_defensa", 0.0)
        x = self.casa.media() * math.exp(a_l + d_v + atk * cl + dfn * cv)
        y = self.fuera.media() * math.exp(a_v + d_l + atk * cv + dfn * cl)
        return min(6.0, max(0.15, x)), min(6.0, max(0.15, y))

    def actualizar(self, p, esperado):
        c = self.c
        lados = (p["local"], p["visita"])
        goles = (p["goles_local"], p["goles_visita"])
        tiros = (p["puerta_local"], p["puerta_visita"])
        hay_tiros = None not in tiros
        inicio = [self.fuerza(e) for e in lados]
        for i, e in enumerate(lados):  # el ascendido arranca de su punto de partida
            if e not in self.equipos:
                self.ataque[e], self.defensa[e] = inicio[i]
                self.equipos.add(e)
        for i in (0, 1):
            y = goles[i]
            if hay_tiros:
                conversion = self.goles_con_tiros.media() / max(self.tiros.media(), 1.0)
                y = c["peso_goles"] * goles[i] + (1 - c["peso_goles"]) * tiros[i] * conversion
            paso = c["k"] * (y - esperado[i])
            self.ataque[lados[i]] += paso
            self.defensa[lados[1 - i]] += paso
        self.casa.sumar(goles[0])
        self.fuera.sumar(goles[1])
        for i, e in enumerate(lados):
            self.ultimo[e] = p["fecha"]
            if hay_tiros:
                self.tiros.sumar(tiros[i])
                self.goles_con_tiros.sumar(goles[i])
        self.fecha = p["fecha"]


def recorrer(partidos, conf):
    """([(goles esperados local, visita) antes de cada partido], estado final). Mismo orden que `partidos`."""
    estado, salida = Estado(conf), []
    for grupo in por_fecha(partidos):
        estado.avanzar(grupo[0]["temporada"], grupo[0]["fecha"])
        antes = [estado.esperados(p["local"], p["visita"], p["fecha"]) for p in grupo]
        for p, x in zip(grupo, antes):
            estado.actualizar(p, x)
        salida += antes
    return salida, estado


def poisson(media):
    p = [math.exp(-media)]
    for k in range(1, MAX_GOLES + 1):
        p.append(p[-1] * media / k)
    return p


def tau(i, j, x, y, rho):
    """Corrección de Dixon-Coles para 0-0, 1-0, 0-1 y 1-1."""
    if i > 1 or j > 1:
        return 1.0
    if i == 0:
        return 1 - x * y * rho if j == 0 else 1 + x * rho
    return 1 + y * rho if j == 0 else 1 - rho


def matriz(x, y, rho=0.0):
    """m[i][j] = probabilidad de que el local meta i y la visita j."""
    a, b = poisson(x), poisson(y)
    m = [[a[i] * b[j] for j in range(MAX_GOLES + 1)] for i in range(MAX_GOLES + 1)]
    for i in (0, 1):
        for j in (0, 1):
            m[i][j] *= max(0.0, tau(i, j, x, y, rho))
    total = sum(map(sum, m))
    return [[v / total for v in fila] for fila in m]


LINEAS_TOTAL = (1.5, 2.5, 3.5, 4.5)
LINEAS_EQUIPO = (0.5, 1.5, 2.5)


def mercados(m):
    """Probabilidades de 'más de' del total y de cada equipo, y ganador a 3 vías (solo como vara en S2)."""
    n = len(m)
    totales = [0.0] * (2 * n - 1)
    local, visita = [sum(f) for f in m], [sum(m[i][j] for i in range(n)) for j in range(n)]
    gana = empata = 0.0
    for i in range(n):
        for j in range(n):
            totales[i + j] += m[i][j]
            if i > j:
                gana += m[i][j]
            elif i == j:
                empata += m[i][j]

    def mas_de(dist, linea):
        return max(0.0, min(1.0, 1 - sum(dist[:int(linea) + 1])))

    return {"total": {t: mas_de(totales, t) for t in LINEAS_TOTAL},
            "local": {t: mas_de(local, t) for t in LINEAS_EQUIPO},
            "visita": {t: mas_de(visita, t) for t in LINEAS_EQUIPO},
            "tres": (gana, empata, 1 - gana - empata)}


def referencias(partidos, equipo_n=EQUIPO_N):
    """Referencias simples, con lo anterior nada más: goles esperados por la liga y por los promedios del equipo."""
    salida = []
    casa, fuera = Ventana(1.5, LIGA_N), Ventana(1.15, LIGA_N)
    equipos = {}

    def de(e):
        return equipos.setdefault(e, (Ventana(None, equipo_n), Ventana(None, equipo_n)))

    for grupo in por_fecha(partidos):
        for p in grupo:
            c, f = casa.media(), fuera.media()
            ventaja, todos = (c - f) / 2, (c + f) / 2
            (gf_l, gc_l), (gf_v, gc_v) = de(p["local"]), de(p["visita"])
            val = lambda v: v.media() if v.cola else todos
            equipo = (max(0.15, (val(gf_l) + val(gc_v)) / 2 + ventaja),
                      max(0.15, (val(gf_v) + val(gc_l)) / 2 - ventaja))
            salida.append({"liga": (c, f), "equipo": equipo})
        for p in grupo:
            g = (p["goles_local"], p["goles_visita"])
            casa.sumar(g[0])
            fuera.sumar(g[1])
            for i, e in enumerate((p["local"], p["visita"])):
                de(e)[0].sumar(g[i])
                de(e)[1].sumar(g[1 - i])
    return salida


def elo(partidos, conf):
    """[(ventaja Elo del local en cientos, promedio liga local, promedio liga visita)] antes de cada partido."""
    fuerza, temporada, salida = {}, None, []
    equipos, vistos = equipos_por_temporada(partidos), set()
    casa, fuera = Ventana(1.5, LIGA_N), Ventana(1.15, LIGA_N)
    for grupo in por_fecha(partidos):
        if grupo[0]["temporada"] != temporada:
            anterior = equipos.get(temporada)
            temporada = grupo[0]["temporada"]
            fuerza = {k: 1500 + (v - 1500) * conf["arrastre"] for k, v in fuerza.items()}
            if anterior is not None:  # saber quién juega la temporada no adelanta ningún resultado
                for e in equipos[temporada] - anterior:
                    fuerza[e] = 1500 + conf["nuevo"]
        cambios = []
        for p in grupo:
            h, a = p["local"], p["visita"]
            dif = fuerza.get(h, 1500) - fuerza.get(a, 1500) + conf["casa"]
            salida.append((dif / 100, casa.media(), fuera.media()))
            margen = p["goles_local"] - p["goles_visita"]
            real = 1 if margen > 0 else 0.5 if margen == 0 else 0
            mult = math.log(abs(margen) + 1) + 1 if margen else 1
            cambios.append((h, a, conf["k"] * mult * (real - 1 / (1 + 10 ** (-dif / 400)))))
        for h, a, c in cambios:
            fuerza[h], fuerza[a] = fuerza.get(h, 1500) + c, fuerza.get(a, 1500) - c
        for p in grupo:
            casa.sumar(p["goles_local"])
            fuera.sumar(p["goles_visita"])
    return salida


def nombre(liga):
    return LIGAS[liga][0]
