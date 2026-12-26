"""NHL H2: goles esperados por equipo. Solo biblioteca estándar; no usa nada de la NBA ni de la NFL.

Cada fecha se proyecta SOLO con partidos de fechas anteriores.
Se arma por partes:
  1. Goles en los 3 periodos SIN portería vacía: ataque y defensa de cada equipo (mezcla de goles y tiros),
     localía, partidos seguidos y portero titular.
  2. Portería vacía: aparte, según la frecuencia reciente de la liga y quién va ganando en lo esperado.
  3. Empate tras 60 minutos: prórroga y penales aparte; el ganador suma un gol al marcador final.
"""
import math
from collections import deque
from datetime import date, timedelta

LIGA_N = 1500     # partidos recientes para los promedios de la liga
EQUIPO_N = 82     # partidos recientes para la referencia "promedio del equipo"
ARRASTRE_PORTERO = 0.7   # cuánto de la historia de un portero pasa a la siguiente temporada
PESO_HABITUAL = 0.1      # qué tan rápido cambia "el portero de siempre" de un equipo


def cargar_partidos(db):
    """Partidos terminados con periodos que cuadran, en orden de fecha."""
    partidos = {}
    for g, season, tipo, fecha, local, visita, gl, gv, final in db.execute(
            "SELECT game_id,season,tipo,fecha,local,visita,goles_local,goles_visita,final FROM partidos "
            "WHERE estado='final' AND final IS NOT NULL"):
        partidos[g] = {"id": g, "season": season, "tipo": tipo, "fecha": fecha, "local": local, "visita": visita,
                       "final": final, "marcador": (gl, gv), "reg": None, "tiros": None, "vacia": (0, 0),
                       "titular": [None, None], "porteros": [], "periodos": {}}
    for g, gl, gv, tl, tv in db.execute("SELECT game_id,SUM(goles_local),SUM(goles_visita),SUM(tiros_local),"
                                        "SUM(tiros_visita) FROM periodos WHERE periodo<=3 GROUP BY game_id"):
        if g in partidos:
            partidos[g]["reg"] = (gl, gv)
            partidos[g]["tiros"] = None if tl is None or tv is None else (tl, tv)
    for g, n, gl, gv in db.execute("SELECT game_id,periodo,goles_local,goles_visita FROM periodos WHERE periodo<=3"):
        if g in partidos:
            partidos[g]["periodos"][n] = (gl, gv)
    for g, l, v in db.execute("SELECT game_id,local,visita FROM vacias"):
        if g in partidos:
            partidos[g]["vacia"] = (l, v)
    for g, pid, local, titular, tiros, atajadas in db.execute(
            "SELECT game_id,player_id,local,titular,tiros,atajadas FROM porteros"):
        if g in partidos:
            lado = 0 if local else 1
            if titular:
                partidos[g]["titular"][lado] = pid
            if tiros:
                partidos[g]["porteros"].append((pid, tiros, atajadas or 0))
    return sorted((p for p in partidos.values() if p["reg"]), key=lambda p: (p["fecha"], p["id"]))


class Ventana:
    """Promedio de los últimos n valores; mientras no haya ninguno devuelve el valor inicial."""

    def __init__(self, inicial, n):
        self.cola, self.suma, self.n, self.inicial = deque(), 0.0, n, inicial

    def sumar(self, x):
        self.cola.append(x)
        self.suma += x
        if len(self.cola) > self.n:
            self.suma -= self.cola.popleft()

    def media(self):
        return self.suma / len(self.cola) if self.cola else self.inicial


def logistica(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


class Estado:
    """Todo lo que el modelo sabe hasta un momento dado."""

    def __init__(self, conf):
        self.conf = conf
        self.ataque, self.defensa, self.ultimo, self.temporada = {}, {}, {}, None
        self.porteros, self.habitual = {}, {}      # id -> [atajadas de más, tiros]; equipo -> nivel habitual
        lg = lambda x, n=LIGA_N: Ventana(x, n)
        self.goles, self.goles_tiros, self.tiros = lg(2.6, 2 * LIGA_N), lg(29.5, 2 * LIGA_N), lg(29.5, 2 * LIGA_N)
        self.localia, self.vacia, self.sv = lg(0.25), lg(0.15, 2 * LIGA_N), lg(0.91, 2 * LIGA_N)
        self.empate, self.penales = lg(0.23), lg(0.4, 500)

    def nueva_temporada(self, temporada):
        if temporada == self.temporada:
            return
        if self.temporada is not None:
            a = self.conf["arrastre"]
            self.ataque = {k: v * a for k, v in self.ataque.items()}
            self.defensa = {k: v * a for k, v in self.defensa.items()}
            self.habitual = {k: v * ARRASTRE_PORTERO for k, v in self.habitual.items()}
            for x in self.porteros.values():
                x[0] *= ARRASTRE_PORTERO
                x[1] *= ARRASTRE_PORTERO
        self.temporada = temporada

    def nivel_portero(self, pid):
        """Porcentaje de atajadas por encima de la liga, frenado hacia cero cuando hay pocos tiros."""
        x = self.porteros.get(pid)
        return x[0] / (x[1] + self.conf["k_portero"]) if x else 0.0

    def seguido(self, equipo, fecha):
        """1 si el equipo jugó ayer."""
        ayer = (date.fromisoformat(fecha) - timedelta(days=1)).isoformat()
        return 1 if self.ultimo.get(equipo) == ayer else 0

    def base(self, local, visita, fecha, porteros=(None, None)):
        """Goles esperados en 3 periodos SIN portería vacía: (local, visita)."""
        c = self.conf
        media = self.goles.media()
        casa = self.localia.media() / 2
        salida = []
        for equipo, rival, signo, portero_rival in ((local, visita, 1, porteros[1]), (visita, local, -1, porteros[0])):
            x = media + signo * casa + self.ataque.get(equipo, 0) + self.defensa.get(rival, 0)
            x += c.get("seguido_ataque", 0) * self.seguido(equipo, fecha)
            x += c.get("seguido_defensa", 0) * self.seguido(rival, fecha)
            if portero_rival is not None:  # sin dato se supone el portero habitual del rival
                dif = self.nivel_portero(portero_rival) - self.habitual.get(rival, 0.0)
                x -= c["coef_portero"] * dif * self.tiros.media()
            salida.append(max(0.5, x))
        return tuple(salida)

    def proyectar(self, local, visita, fecha, porteros=(None, None)):
        """Pronóstico completo. reg = goles en 60 minutos; final = como queda el marcador (con prórroga/penales)."""
        c = self.conf
        x = self.base(local, visita, fecha, porteros)
        dif = x[0] - x[1]
        vacia = [max(0.0, self.vacia.media() + s * c.get("vacia_dif", 0) * dif) for s in (1, -1)]
        reg = (x[0] + vacia[0], x[1] + vacia[1])
        sh = self.penales.media()
        extra_local = sh * 0.5 + (1 - sh) * logistica(c.get("prorroga_dif", 0) * dif)
        empate = self.empate.media()
        final = (reg[0] + empate * extra_local, reg[1] + empate * (1 - extra_local))
        return {"base": x, "vacia": tuple(vacia), "reg": reg, "final": final, "empate": empate,
                "extra_local": extra_local, "gana_local": logistica(c.get("gana_c0", 0) + c.get("gana_c1", 0.6) * dif)}

    def actualizar(self, p, x):
        """Aprende de un partido terminado. x = lo que se esperaba (base) antes de jugarlo."""
        c = self.conf
        sin = [p["reg"][i] - p["vacia"][i] for i in (0, 1)]
        tiros = None if p["tiros"] is None else [p["tiros"][i] - p["vacia"][i] for i in (0, 1)]
        por_tiro = self.goles.media() / self.goles_tiros.media()
        equipos = (p["local"], p["visita"])
        for i in (0, 1):
            y = sin[i] if tiros is None else c["peso_goles"] * sin[i] + (1 - c["peso_goles"]) * tiros[i] * por_tiro
            error = c["k"] * (y - x[i])
            self.ataque[equipos[i]] = self.ataque.get(equipos[i], 0) + error
            self.defensa[equipos[1 - i]] = self.defensa.get(equipos[1 - i], 0) + error
        for i in (0, 1):
            pid = p["titular"][i]
            if pid is not None:
                viejo = self.habitual.get(equipos[i], 0.0)
                self.habitual[equipos[i]] = viejo + PESO_HABITUAL * (self.nivel_portero(pid) - viejo)
            self.ultimo[equipos[i]] = p["fecha"]
        sv_liga = self.sv.media()
        for pid, recibidos, atajadas in p["porteros"]:
            x_p = self.porteros.setdefault(pid, [0.0, 0.0])
            x_p[0] += atajadas - recibidos * sv_liga
            x_p[1] += recibidos
            self.sv.sumar(atajadas / recibidos)
        for i in (0, 1):
            self.goles.sumar(sin[i])
            self.vacia.sumar(p["vacia"][i])
            if tiros is not None:
                self.tiros.sumar(p["tiros"][i])
                self.goles_tiros.sumar(tiros[i])
        self.localia.sumar(sin[0] - sin[1])
        self.empate.sumar(0 if p["final"] == "REG" else 1)
        if p["final"] != "REG":
            self.penales.sumar(1 if p["final"] == "SO" else 0)


def por_fecha(partidos):
    grupo = []
    for p in partidos:
        if grupo and p["fecha"] != grupo[0]["fecha"]:
            yield grupo
            grupo = []
        grupo.append(p)
    if grupo:
        yield grupo


def recorrer(partidos, conf, con_portero=True):
    """Devuelve ({game_id: pronóstico hecho antes de su fecha}, estado final)."""
    estado, salida = Estado(conf), {}
    for grupo in por_fecha(partidos):
        estado.nueva_temporada(grupo[0]["season"])
        for p in grupo:
            salida[p["id"]] = estado.proyectar(p["local"], p["visita"], p["fecha"],
                                               p["titular"] if con_portero else (None, None))
        for p in grupo:
            estado.actualizar(p, salida[p["id"]]["base"])
    return salida, estado


def referencias(partidos):
    """Las dos referencias simples, también calculadas solo con lo anterior:
    liga = promedio de local y de visita; equipo = (lo que anota uno + lo que permite el otro) / 2, con localía."""
    salida, equipos = {}, {}
    lados = {(m, i): Ventana(3.0 if i == 0 else 2.7, LIGA_N) for m in ("reg", "final") for i in (0, 1)}
    gana = Ventana(0.54, LIGA_N)

    def de(equipo):
        return equipos.setdefault(equipo, {k: Ventana(None, EQUIPO_N) for k in
                                           (("reg", 0), ("reg", 1), ("final", 0), ("final", 1))})

    for grupo in por_fecha(partidos):
        for p in grupo:
            liga, equipo = {"gana_local": gana.media()}, {}
            for m in ("reg", "final"):
                l, v = lados[m, 0].media(), lados[m, 1].media()
                liga[m] = (l, v)
                casa, todos = (l - v) / 2, (l + v) / 2
                h, a = de(p["local"]), de(p["visita"])
                gf = lambda t, i: t[m, i].media() if t[m, i].cola else todos
                equipo[m] = ((gf(h, 0) + gf(a, 1)) / 2 + casa, (gf(a, 0) + gf(h, 1)) / 2 - casa)
            salida[p["id"]] = {"liga": liga, "equipo": equipo}
        for p in grupo:
            for m, marca in (("reg", p["reg"]), ("final", p["marcador"])):
                for i, eq in enumerate((p["local"], p["visita"])):
                    lados[m, i].sumar(marca[i])
                    de(eq)[m, 0].sumar(marca[i])
                    de(eq)[m, 1].sumar(marca[1 - i])
            gana.sumar(1 if p["marcador"][0] > p["marcador"][1] else 0)
    return salida


def elo(partidos, conf):
    """{game_id: ventaja Elo del local (en cientos de puntos)} antes de cada fecha."""
    fuerza, temporada, salida = {}, None, {}
    for grupo in por_fecha(partidos):
        if grupo[0]["season"] != temporada:
            temporada = grupo[0]["season"]
            fuerza = {k: 1500 + (v - 1500) * conf["arrastre"] for k, v in fuerza.items()}
        cambios = []
        for p in grupo:
            h, a = p["local"], p["visita"]
            dif = fuerza.get(h, 1500) - fuerza.get(a, 1500) + conf["casa"]
            salida[p["id"]] = dif / 100
            margen = p["marcador"][0] - p["marcador"][1]
            real = 1 if margen > 0 else 0
            k = conf["k"] * math.log(abs(margen) + 1) * 2.2 / (0.001 * (dif if real else -dif) + 2.2)
            cambios.append((h, a, k * (real - 1 / (1 + 10 ** (-dif / 400)))))
        for h, a, c in cambios:
            fuerza[h], fuerza[a] = fuerza.get(h, 1500) + c, fuerza.get(a, 1500) - c
    return salida
