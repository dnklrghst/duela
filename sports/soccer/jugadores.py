"""Soccer S6: lo que se espera de cada jugador. Solo biblioteca estándar.

  python -m sports.soccer.jugadores             examina con lo guardado en parametros_jugadores.json
  python -m sports.soccer.jugadores --ajustar   vuelve a elegir (solo con partidos antes de CORTE)

  esperado = minutos esperados / 90 * producción por 90 minutos * ajuste por rival * local o visita
La producción por 90 se acerca al promedio de su posición cuando el jugador tiene pocos minutos.

De jugadores solo hay la temporada actual: se ajusta con los partidos antes de CORTE y se examina con los de después.
Activo = falla menos que DOS referencias (promedio de sus últimos 5 partidos y de toda la temporada) con todo el
intervalo del 90%.
"""
import json
import sys
import unicodedata
from pathlib import Path

from core import util
from sports.soccer import evaluar as g, historial
from sports.soccer.ligas import LIGAS

PARAMETROS = Path(__file__).with_name("parametros_jugadores.json")
CORTE = "2026-11-01"
PREVIOS = 3          # apariciones antes de poder proyectar a un jugador
RECIENTES = 5
MIN_EXAMEN = 500
MIN_TITULARES = 7    # titulares reconocidos para dar por buena una alineación
STATS = ("goles", "asistencias", "tiros", "puerta", "faltas", "atajadas")
REJILLA_PESO = (0.85, 0.9, 0.95, 1.0)   # cuánto pesa cada partido anterior respecto al siguiente
REJILLA_K = (1, 2, 4, 8, 16, 32)        # "partidos completos" del promedio de su posición que se mezclan
REJILLA_RIVAL = (0.0, 0.25, 0.5, 0.75, 1.0)


def llano(nombre):
    t = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode().lower()
    return " ".join(t.replace(".", " ").replace("-", " ").replace("'", "").split())


def grupo(posicion):
    """POR, DEF, MED, DEL o None (suplente sin posición en ese partido)."""
    p = (posicion or "").split("-")[0]
    if p == "G":
        return "POR"
    if p in ("CD", "RB", "LB", "SW"):
        return "DEF"
    if p in ("F", "CF", "RF", "LF", "RCF", "LCF"):
        return "DEL"
    if p.endswith("M"):
        return "MED"
    return None


def cargar_filas(db):
    """Quien jugó al menos un minuto, en orden de fecha."""
    columnas = ("liga", "fecha", "local", "visita", "equipo", "player_id", "nombre", "posicion", "titular",
                "minutos") + STATS + ("recibidas", "amarillas", "rojas")
    return [dict(zip(columnas, f)) for f in db.execute(
        "SELECT %s FROM jugadores WHERE minutos>0 ORDER BY fecha, liga, local" % ",".join(columnas))]


class Libro:
    """Lo que se sabe hasta un momento dado."""

    def __init__(self, stats=STATS):
        self.stats = stats    # qué datos se suman (S7 agrega otros)
        self.jugadores = {}   # (liga, id) -> {"nombre","equipo","grupo","partidos":[fila]}
        self.posicion = {}    # (liga, grupo) -> {stat: suma, "min": suma}
        self.permitido = {}   # (liga, equipo) -> [{stat: lo que le hicieron}]
        self.liga = {}        # (liga, stat) -> [suma, equipos-partido]
        self.lado = {}        # (stat, en casa) -> [suma, equipos-partido]
        self.rol = {1: [85.0 * 10, 10], 0: [22.0 * 10, 10]}   # minutos de titular y de suplente

    def agregar(self, filas):
        """Todos los jugadores de una misma fecha."""
        equipos = {}
        for f in filas:
            llave = (f["liga"], f["player_id"])
            j = self.jugadores.setdefault(llave, {"id": f["player_id"], "nombre": f["nombre"], "equipo": f["equipo"], "grupo": None,
                                                  "partidos": []})
            j["equipo"], j["grupo"] = f["equipo"], grupo(f["posicion"]) or j["grupo"]
            j["partidos"].append(f)
            suma = self.posicion.setdefault((f["liga"], j["grupo"] or "MED"), dict.fromkeys(self.stats + ("min",), 0.0))
            suma["min"] += f["minutos"]
            for s in self.stats:
                suma[s] += f[s] or 0
            self.rol[1 if f["titular"] else 0][0] += f["minutos"]
            self.rol[1 if f["titular"] else 0][1] += 1
            x = equipos.setdefault((f["liga"], f["local"], f["visita"], f["equipo"]), dict.fromkeys(self.stats, 0))
            for s in self.stats:
                x[s] += f[s] or 0
        for (liga, local, visita, equipo), x in equipos.items():
            rival = visita if equipo == local else local
            self.permitido.setdefault((liga, rival), []).append(x)
            for s in self.stats:
                for llave, d in ((( liga, s), self.liga), ((s, equipo == local), self.lado)):
                    t = d.setdefault(llave, [0.0, 0])
                    t[0] += x[s]
                    t[1] += 1

    def minutos(self, j, peso, titular=None):
        """Minutos esperados. titular None = sin alineación: se pondera su costumbre de ser titular."""
        sumas = {1: [0.0, 0.0], 0: [0.0, 0.0]}
        w = 1.0
        for f in reversed(j["partidos"]):
            x = sumas[1 if f["titular"] else 0]
            x[0] += w * f["minutos"]
            x[1] += w
            w *= peso
        medio = {r: (sumas[r][0] + 2 * self.rol[r][0] / self.rol[r][1]) / (sumas[r][1] + 2) for r in (0, 1)}
        if titular is not None:
            return medio[1 if titular else 0]
        p = sumas[1][1] / (sumas[1][1] + sumas[0][1])
        return p * medio[1] + (1 - p) * medio[0]

    def base(self, liga, j, stat, peso, rival, en_casa):
        """Lo que no depende de k ni del peso del rival: (suma, partidos completos, promedio posición,
        cuánto permite el rival entre lo normal, factor de local o visita)."""
        suma = completos = 0.0
        w = 1.0
        for f in reversed(j["partidos"]):
            suma += w * (f[stat] or 0)
            completos += w * f["minutos"] / 90
            w *= peso
        pos = self.posicion.get((liga, j["grupo"] or "MED"))
        previo = pos[stat] / (pos["min"] / 90) if pos and pos["min"] else 0.0
        total = self.liga.get((liga, stat))
        normal = total[0] / total[1] if total and total[1] else 0.0
        suyos = self.permitido.get((liga, rival), [])[-10:]
        razon = ((sum(x[stat] for x in suyos) + 5 * normal) / (len(suyos) + 5)) / normal if normal else 1.0
        aqui, alla = self.lado.get((stat, en_casa)), self.lado.get((stat, not en_casa))
        casa = 1.0
        if aqui and alla and aqui[0] and alla[0]:
            casa = aqui[0] / aqui[1] / ((aqui[0] + alla[0]) / (aqui[1] + alla[1]))
        return suma, completos, previo, razon, casa


def esperado(base, minutos, k, rival):
    suma, completos, previo, razon, casa = base
    return minutos / 90 * (suma + k * previo) / (completos + k) * razon ** rival * casa


def aplica(stat, j):
    return (j["grupo"] == "POR") == (stat == "atajadas")


def casos(filas):
    """{stat: {peso: [caso]}} recorriendo en orden: cada fecha usa solo lo anterior."""
    libro, salida = Libro(), {s: {p: [] for p in REJILLA_PESO} for s in STATS}
    for dia in m_por_fecha(filas):
        for f in dia:
            j = libro.jugadores.get((f["liga"], f["player_id"]))
            if not j or len(j["partidos"]) < PREVIOS:
                continue
            rival = f["visita"] if f["equipo"] == f["local"] else f["local"]
            for peso in REJILLA_PESO:
                sin, con = libro.minutos(j, peso), libro.minutos(j, peso, bool(f["titular"]))
                for s in STATS:
                    if not aplica(s, j):
                        continue
                    suyos = [x[s] or 0 for x in j["partidos"]]
                    salida[s][peso].append({
                        "fecha": f["fecha"], "liga": f["liga"], "real": f[s] or 0, "min": sin, "min_alineacion": con,
                        "base": libro.base(f["liga"], j, s, peso, rival, f["equipo"] == f["local"]),
                        "reciente": sum(suyos[-RECIENTES:]) / len(suyos[-RECIENTES:]),
                        "temporada": sum(suyos) / len(suyos)})
        libro.agregar(dia)
    return salida


def m_por_fecha(filas):
    grupo_, fecha = [], None
    for f in filas:
        if grupo_ and f["fecha"] != fecha:
            yield grupo_
            grupo_ = []
        grupo_.append(f)
        fecha = f["fecha"]
    if grupo_:
        yield grupo_


def error(lista, k, rival, minutos="min"):
    return sum((esperado(c["base"], c[minutos], k, rival) - c["real"]) ** 2 for c in lista) / len(lista)


def ajustar(por_peso):
    mejor = None
    for peso, lista in por_peso.items():
        viejos = [c for c in lista if c["fecha"] < CORTE]
        if len(viejos) < MIN_EXAMEN:
            return None
        for k in REJILLA_K:
            for rival in REJILLA_RIVAL:
                e = error(viejos, k, rival)
                if mejor is None or e < mejor[0]:
                    mejor = (e, {"peso": peso, "k": k, "rival": rival})
    return mejor[1]


def examinar(por_peso, par):
    nuevos = [c for c in por_peso[par["peso"]] if c["fecha"] >= CORTE]
    if not nuevos:
        return None
    modelo = [(esperado(c["base"], c["min"], par["k"], par["rival"]) - c["real"]) ** 2 for c in nuevos]
    res = {"casos": len(nuevos), "error": g.media(modelo), "con_alineacion": error(
        nuevos, par["k"], par["rival"], "min_alineacion"),
        "dicho": g.media([esperado(c["base"], c["min"], par["k"], par["rival"]) for c in nuevos]),
        "paso": g.media([c["real"] for c in nuevos])}
    for ref in ("reciente", "temporada"):
        otro = [(c[ref] - c["real"]) ** 2 for c in nuevos]
        difs = [b - a for a, b in zip(modelo, otro)]
        res[ref] = {"error": g.media(otro), "mejora": g.media(difs), "ic90": g.intervalo(nuevos, difs)}
    res["activo"] = len(nuevos) >= MIN_EXAMEN and all(res[r]["ic90"][0] > 0 for r in ("reciente", "temporada"))
    return res


def principal(argv, raiz=util.RAIZ, hablar=util.hablar, parametros=PARAMETROS):
    db = historial.abrir(raiz)
    try:
        filas = cargar_filas(db)
    finally:
        db.close()
    if not filas:
        hablar("SOCCER: no hay datos de jugadores. Corre primero Cargar_SOCCER.cmd.")
        return 1
    todos = casos(filas)
    if "--ajustar" in argv:
        par = {s: ajustar(todos[s]) for s in STATS}
    else:
        par = json.loads(Path(parametros).read_text(encoding="utf-8"))["stats"]
    dicho = ["Jugadores: %d apariciones, %s a %s. Ajuste antes de %s, examen desde esa fecha. Error = promedio del "
             "cuadrado de la falla (menos es mejor)." % (len(filas), filas[0]["fecha"], filas[-1]["fecha"], CORTE),
             "  dato          casos   Duela  Últimos5  Temporada  con alineación  dijo/pasó    estado"]
    activos = []
    for s in STATS:
        res = par.get(s) and examinar(todos[s], par[s])
        if not res:
            dicho.append("  %-12s sin partidos suficientes" % s)
            continue
        if res["activo"]:
            activos.append(s)
        dicho.append("  %-12s %6d  %7.4f  %7.4f  %8.4f  %10.4f      %5.2f/%5.2f  %s" % (
            s, res["casos"], res["error"], res["reciente"]["error"], res["temporada"]["error"],
            res["con_alineacion"], res["dicho"], res["paso"], "ACTIVO" if res["activo"] else "no demostrado"))
    dicho.append("Una sola temporada y pocos meses de examen. No hay líneas de jugador: no se mide ventaja.")
    for linea in dicho:
        hablar(linea)
    if "--ajustar" in argv:
        Path(parametros).write_text(json.dumps({"stats": par, "activos": activos}, indent=1) + "\n", encoding="utf-8")
    (Path(raiz) / "datos" / "soccer_examen_jugadores.txt").write_text("\n".join(dicho) + "\n", encoding="utf-8")
    hablar("SOCCER: resultado guardado en datos\\soccer_examen_jugadores.txt")
    return 0


# ---------------------------------------------------------------- para la página

def preparar(db, liga, fecha):
    libro = Libro()
    for dia in m_por_fecha([f for f in cargar_filas(db) if f["liga"] == liga and f["fecha"] < fecha]):
        libro.agregar(dia)
    return libro


def plantel(libro, liga, equipo):
    """Quienes aparecieron en alguno de los últimos 5 partidos del equipo."""
    suyos = [j for (l, _), j in libro.jugadores.items() if l == liga and j["equipo"] == equipo]
    fechas = sorted({f["fecha"] for j in suyos for f in j["partidos"] if f["equipo"] == equipo})[-5:]
    return [j for j in suyos if j["partidos"][-1]["fecha"] in fechas]


def proyectar(libro, liga, equipo, rival, en_casa, par, activos, alineacion=None, fuera=()):
    """[jugador] ordenados por minutos. alineacion = {"titulares": [[nombre, pos]], "banca": [...]} si ya salió."""
    roles = {}
    if alineacion:
        for tipo, titular in (("titulares", True), ("banca", False)):
            for x in alineacion.get(tipo, []):
                roles[llano(x[0])] = titular
    fuera = {llano(x) for x in fuera}
    squad = plantel(libro, liga, equipo)
    # Las alineaciones vienen de otra fuente: si los nombres casi no coinciden, mejor no usarla que borrar jugadores
    if sum(roles.get(llano(j["nombre"])) is True for j in squad) < MIN_TITULARES:
        roles = {}
    salida = []
    for j in squad:
        nombre = llano(j["nombre"])
        if len(j["partidos"]) < PREVIOS or nombre in fuera or (roles and nombre not in roles):
            continue
        titular = roles.get(nombre) if roles else None
        x = {"id": j["id"], "n": j["nombre"], "g": j["grupo"] or "MED", "pj": len(j["partidos"]), "t": titular, "s": {}}
        for s in STATS:
            if not aplica(s, j):
                continue
            p = par.get(s)
            if p and s in activos:
                base = libro.base(liga, j, s, p["peso"], rival, en_casa)
                x["s"][s] = round(esperado(base, libro.minutos(j, p["peso"], titular), p["k"], p["rival"]), 2)
            else:  # apagado: se muestra su promedio reciente, como referencia
                suyos = [f[s] or 0 for f in j["partidos"]][-RECIENTES:]
                x["s"][s] = round(sum(suyos) / len(suyos), 2)
        peso = (par.get("tiros") or {}).get("peso", 0.95)
        x["m"] = round(libro.minutos(j, peso, titular))
        salida.append(x)
    salida.sort(key=lambda x: (x["t"] is False, -x["m"], x["n"]))
    return salida, bool(roles)


if __name__ == "__main__":
    util.hablar("== SOCCER: proyecciones de jugador contra su promedio ==")
    sys.exit(principal(sys.argv[1:]))
