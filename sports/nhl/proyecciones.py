"""NHL H5: proyecciones de jugador. Solo biblioteca estándar.

Cada fecha se proyecta SOLO con partidos de fechas anteriores.
Patinadores: minutos (toi) esperados x producción por segundo, contra lo que permite el rival, localía y, en hits y
bloqueos, la arena donde se anota. Goles: mezcla de goles anotados y tiros x puntería; los de power play aparte.
Atajadas: tiros que se esperan del rival x porcentaje de atajadas del portero.
Puntos en power play NO se proyectan: la fuente no trae minutos ni asistencias en power play.
Las bajas no mueven los minutos de los compañeros; solo se quita de la lista al que no juega.
"""
from collections import deque

STATS = ("tiros", "goles", "asistencias", "puntos", "bloqueos", "hits")
# posiciones dentro de cada fila de patinador
G, A, TIROS, HITS, BLOQ, GPP, PIM = range(7)
COLUMNA = {"tiros": TIROS, "goles": G, "asistencias": A, "bloqueos": BLOQ, "hits": HITS}
CON_ARENA = (HITS, BLOQ)
NC = 7                 # columnas
RECIENTE = 10          # partidos de la referencia "promedio reciente"
LARGO = 82             # partidos de la referencia "promedio largo"
MIN_PREVIOS = 10       # partidos antes de opinar de un jugador
EQUIPO_DECAE = 0.97    # memoria de lo que permite un equipo (unos 30 partidos)
EQUIPO_FRENO = 10      # partidos "promedio de liga" que se mezclan
ARENA_FRENO = 40
LIGA_DECAE = 0.9995    # memoria de la liga, por jugador-partido


# ---------------------------------------------------------------- datos
def cargar(db):
    """[(fecha, season, patinadores, porteros)] en orden. Solo partidos terminados."""
    casa = dict(db.execute("SELECT game_id,local FROM partidos WHERE estado='final'"))
    dias = {}
    for g, season, fecha, pid, nombre, equipo, rival, local, pos, seg, *x in db.execute(
            "SELECT game_id,season,fecha,player_id,nombre,equipo,rival,local,posicion,segundos,goals,assists,"
            "shots_on_goal,hits,blocked_shots,power_play_goals,pim FROM patinadores"):
        if g in casa and seg:
            dia = dias.setdefault(fecha, (season, [], []))
            dia[1].append((g, pid, nombre, equipo, rival, local, "D" if pos == "D" else "F", seg,
                           tuple(v or 0 for v in x), casa[g]))
    for g, fecha, pid, nombre, equipo, rival, local, titular, tiros, atajadas in db.execute(
            "SELECT game_id,fecha,player_id,nombre,equipo,rival,local,titular,tiros,atajadas FROM porteros"):
        if g in casa and fecha in dias and tiros:
            dias[fecha][2].append((g, pid, nombre, equipo, rival, local, titular or 0, tiros, atajadas or 0))
    return [(f,) + dias[f] for f in sorted(dias)]


# ---------------------------------------------------------------- lo que se sabe de cada quien
class Jugador:
    __slots__ = ("s", "adj", "seg", "n", "toi", "rec", "largo", "nombre", "equipo", "pos", "ultimo", "temporada")

    def __init__(self, temporada):
        self.s, self.adj, self.seg, self.n, self.toi = [0.0] * NC, [0.0, 0.0], 0.0, 0, {}
        self.rec, self.largo, self.temporada = deque(maxlen=RECIENTE), deque(maxlen=LARGO), temporada


class Promedio:
    """Promedio con memoria que decae; 'freno' lo acerca a un valor de partida cuando hay pocos datos."""
    __slots__ = ("suma", "peso")

    def __init__(self):
        self.suma = self.peso = 0.0

    def sumar(self, x, decae):
        self.suma, self.peso = self.suma * decae + x, self.peso * decae + 1

    def media(self, partida, freno=0.0):
        return (self.suma + partida * freno) / (self.peso + freno) if self.peso + freno else partida


class Estado:
    def __init__(self, decae=0.98, alfas=(0.15,)):
        self.decae, self.alfas = decae, alfas
        self.jugadores, self.equipos, self.porteros = {}, {}, {}
        self.liga = {p: [Promedio() for _ in range(NC + 1)] for p in "FD"}  # columnas y segundos
        self.liga_equipo = [Promedio() for _ in range(NC)]                  # total de un equipo por partido
        self.casa = [[Promedio(), Promedio()] for _ in range(NC)]           # [local, visita]
        self.arena = {}          # equipo -> ([hits, bloqueos] en su arena, [hits, bloqueos] de visitante)
        self.liga_arena = [Promedio(), Promedio()]
        self.sv = Promedio()
        self.tiros_equipo = {}   # equipo -> (tiros a favor, tiros en contra) por partido
        self.liga_tiros = Promedio()

    # ---- factores (1 = promedio de la liga) ----
    def permite(self, rival, c):
        liga = self.liga_equipo[c].media(0.0)
        x = self.equipos.get(rival)
        return x[c].media(liga, EQUIPO_FRENO) / liga if x and liga else 1.0

    def castigos(self, rival):
        """Qué tanto castigan al rival: más castigos, más power play para quien lo enfrenta."""
        liga = self.liga_equipo[PIM].media(0.0)
        x = self.equipos.get(rival)
        return x[NC].media(liga, EQUIPO_FRENO) / liga if x and liga else 1.0

    def localia(self, c, local):
        a, b = (p.media(0.0) for p in self.casa[c])
        return (a if local else b) * 2 / (a + b) if a + b else 1.0

    def factor_arena(self, sede, c):
        i = CON_ARENA.index(c)
        x = self.arena.get(sede)
        liga = self.liga_arena[i].media(0.0)
        if not x or not liga:
            return 1.0
        dentro, fuera = x[0][i].media(liga, ARENA_FRENO), x[1][i].media(liga, ARENA_FRENO)
        return dentro / fuera if fuera else 1.0

    def previo(self, pos, c):
        """Producción por segundo de la liga para su posición."""
        seg = self.liga[pos][NC].media(0.0)
        return self.liga[pos][c].media(0.0) / seg if seg else 0.0

    # ---- referencias simples ----
    @staticmethod
    def promedio(cola, c):
        return sum(x[c] for x in cola) / len(cola)

    # ---- aprender de una fecha ----
    def aprender(self, season, patinadores, porteros):
        totales, sede_de = {}, {}
        for g, pid, nombre, equipo, rival, local, pos, seg, x, sede in patinadores:
            j = self.jugadores.get(pid)
            if j is None:
                j = self.jugadores[pid] = Jugador(season)
            d = self.decae
            j.s = [v * d + n for v, n in zip(j.s, x)]
            for i, c in enumerate(CON_ARENA):
                j.adj[i] = j.adj[i] * d + x[c] / self.factor_arena(sede, c)
            j.seg, j.n, j.temporada = j.seg * d + seg, j.n + 1, season
            for a in self.alfas:
                j.toi[a] = j.toi[a] + a * (seg - j.toi[a]) if a in j.toi else float(seg)
            j.rec.append(x + (seg,))
            j.largo.append(x + (seg,))
            j.nombre, j.equipo, j.pos, j.ultimo = nombre, equipo, pos, g
            t = totales.get((g, equipo))
            if t is None:
                t = totales[g, equipo] = [0] * NC
                sede_de[g, equipo] = (rival, local, sede)
            for c in range(NC):
                t[c] += x[c]
            liga = self.liga[pos]
            for c in range(NC):
                liga[c].sumar(x[c], LIGA_DECAE)
            liga[NC].sumar(seg, LIGA_DECAE)
        for (g, equipo), t in totales.items():
            rival, local, sede = sede_de[g, equipo]
            permitido = self.equipos.setdefault(rival, [Promedio() for _ in range(NC + 1)])
            for c in range(NC):
                permitido[c].sumar(t[c], EQUIPO_DECAE)
                self.liga_equipo[c].sumar(t[c], 0.999)
                self.casa[c][0 if local else 1].sumar(t[c], 0.999)
            propio = self.equipos.setdefault(equipo, [Promedio() for _ in range(NC + 1)])
            propio[NC].sumar(t[PIM], EQUIPO_DECAE)  # sus propios castigos
            favor = self.tiros_equipo.setdefault(equipo, (Promedio(), Promedio()))
            contra = self.tiros_equipo.setdefault(rival, (Promedio(), Promedio()))
            favor[0].sumar(t[TIROS], EQUIPO_DECAE)
            contra[1].sumar(t[TIROS], EQUIPO_DECAE)
            self.liga_tiros.sumar(t[TIROS], 0.999)
        juegos = {}
        for (g, equipo), t in totales.items():
            rival, local, sede = sede_de[g, equipo]
            x = juegos.setdefault(g, [sede, 0, 0])
            x[1] += t[HITS]
            x[2] += t[BLOQ]
        for (g, equipo), t in totales.items():  # la arena: total del partido en casa contra de visitante
            rival, local, sede = sede_de[g, equipo]
            a = self.arena.setdefault(equipo, ([Promedio(), Promedio()], [Promedio(), Promedio()]))
            for i in (0, 1):
                a[0 if local else 1][i].sumar(juegos[g][1 + i], 0.99)
        for g, (sede, hits, bloqueos) in juegos.items():
            self.liga_arena[0].sumar(hits, 0.999)
            self.liga_arena[1].sumar(bloqueos, 0.999)
        for g, pid, nombre, equipo, rival, local, titular, tiros, atajadas in porteros:
            p = self.porteros.get(pid)
            if p is None:
                p = self.porteros[pid] = {"ataj": 0.0, "tiros": 0.0, "rec": deque(maxlen=RECIENTE),
                                          "largo": deque(maxlen=LARGO)}
            p["ataj"], p["tiros"] = p["ataj"] * 0.99 + atajadas, p["tiros"] * 0.99 + tiros
            p["nombre"], p["equipo"] = nombre, equipo
            if titular:
                p["rec"].append(atajadas)
                p["largo"].append(atajadas)
            self.sv.sumar(atajadas / tiros, 0.999)

    # ---- proyectar ----
    def componentes(self, j, rival, local, sede, alfa):
        """Lo que hace falta para proyectar a un patinador; los pesos se aplican en estadistica()."""
        return (j.toi[alfa], j.seg, tuple(j.s), tuple(j.adj),
                tuple(self.previo(j.pos, c) for c in range(NC)),
                tuple(self.permite(rival, c) for c in range(NC)),
                tuple(self.localia(c, local) for c in range(NC)),
                tuple(self.factor_arena(sede, c) for c in CON_ARENA),
                self.castigos(rival))

    def portero(self, pid, equipo, rival, local):
        """(tiros esperados en contra, atajadas y tiros acumulados del portero, sv de la liga, localía)."""
        liga = self.liga_tiros.media(30.0)
        suyo = self.tiros_equipo.get(rival)
        mio = self.tiros_equipo.get(equipo)
        ataque = suyo[0].media(liga, EQUIPO_FRENO) if suyo else liga
        defensa = mio[1].media(liga, EQUIPO_FRENO) if mio else liga
        p = self.porteros.get(pid)
        return (ataque, defensa, liga, p["ataj"] if p else 0.0, p["tiros"] if p else 0.0, self.sv.media(0.9),
                self.localia(TIROS, not local))


def estadistica(k, comp, p):
    """Proyección de una estadística. comp = Estado.componentes(); p = sus ajustes (parametros_jugadores.json)."""
    toi, seg, s, adj, previo, permite, casa, arena, castigos = comp
    c = COLUMNA[k]
    freno = p["freno"]
    x = toi * (s[c] + freno * previo[c]) / (seg + freno)
    if c in CON_ARENA:
        i = CON_ARENA.index(c)
        limpio = toi * (adj[i] + freno * previo[c]) / (seg + freno)
        x += p.get("arena", 0.0) * (limpio * arena[i] - x)
    if k == "goles":
        punteria = (s[G] + p.get("punteria", 100) * previo[G] / previo[TIROS]) / (s[TIROS] + p.get("punteria", 100))
        tiros = toi * (s[TIROS] + freno * previo[TIROS]) / (seg + freno)
        x += p.get("por_tiro", 0.0) * (tiros * punteria - x)
        en_pp = (s[GPP] + freno * previo[GPP]) / max(s[G] + freno * previo[G], 1e-9)  # parte de sus goles en PP
        x *= 1 + p.get("pp", 0.0) * en_pp * (castigos - 1)
    return x * permite[c] ** p.get("rival", 0.0) * casa[c] ** p.get("casa", 0.0)


def patinador(comp, pars):
    """{estadística: proyección}. Los puntos son goles + asistencias, para que cuadren."""
    x = {k: estadistica(k, comp, pars[k]) for k in STATS if k != "puntos"}
    x["puntos"] = x["goles"] + x["asistencias"]
    x["minutos"] = comp[0] / 60
    return x


def atajadas(comp, p):
    ataque, defensa, liga, ataj, tiros, sv_liga, casa = comp
    w = p["peso_rival"]
    esperados = w * ataque + (1 - w) * defensa
    esperados = liga + p["encoge"] * (esperados - liga)
    sv = (ataj + p["freno"] * sv_liga) / (tiros + p["freno"])
    return p.get("parte", 1.0) * esperados * casa ** p.get("casa", 0.0) * sv


# ---------------------------------------------------------------- partidos por jugarse (para H6 y H7)
def estado_actual(dias, par):
    estado = Estado(par["decae"], (par["alfa_toi"],))
    for _, season, patinadores, porteros in dias:
        estado.aprender(season, patinadores, porteros)
    return estado


def de_equipo(estado, par, equipo, rival, local, sede, fuera=()):
    """Proyecciones de quienes jugaron alguno de los últimos 10 partidos del equipo. fuera = ids que no juegan."""
    mios = [(pid, j) for pid, j in estado.jugadores.items() if j.equipo == equipo]
    recientes = set(sorted({j.ultimo for _, j in mios})[-10:])
    salida = []
    for pid, j in mios:
        if j.ultimo in recientes and j.n >= MIN_PREVIOS and pid not in fuera:
            comp = estado.componentes(j, rival, local, sede, par["alfa_toi"])
            salida.append(dict(patinador(comp, par["stats"]), id=pid, nombre=j.nombre, pos=j.pos,
                               reciente={k: (Estado.promedio(j.rec, G) + Estado.promedio(j.rec, A)) if k == "puntos"
                                         else Estado.promedio(j.rec, COLUMNA[k]) for k in STATS}))
    return sorted(salida, key=lambda x: -x["minutos"])
