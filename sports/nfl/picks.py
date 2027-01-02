"""NFL picks P4: picks de jugador para los partidos por jugarse. Lo usa pagina.py (dentro de Actualizar.cmd).

Las líneas son ESTIMADAS (mediana reciente del jugador), no de una casa. Todo es práctica. Antes de cada partido
guarda una foto que no se puede modificar ni borrar (para calificarla después).
"""
import json
from datetime import timedelta
from pathlib import Path

from sports.nfl import ajustes, aprendizaje, historial
from sports.nfl import probabilidad_jugadores as pj
from sports.nfl import proyecciones as pr
from sports.nfl import recolector as r

AQUI = Path(__file__).parent
FUERA = tuple(ajustes.FUERA) + ("Injured Reserve",)
# En la plantilla probable: jugó el último partido de su equipo, o 3 de los últimos 4. Elegido con 2017-2022
# (meter a todos los de los últimos 4 repartía de menos a los titulares).
PARTIDOS_ATRAS, VECES_MINIMAS = 4, 3
ALTA, TOPE_ALTA = 0.81, 0.955      # los mismos cortes que en NBA
DIFIERE = 0.57                     # línea principal: Duela se separa del promedio reciente
MARGEN_MOMIO = 0.05
# Regresos (1-ene-2027, 207 casos 2021-2026): tras faltar 2+ partidos, en el 1o se usa 0.83 de lo normal y en el 2o
# 0.93. Quien lo suplía y subió vuelve a lo de antes (error de 6.4 a 4.2 usos si se toma ese nivel).
AUSENCIA, REGRESO = 2, (0.8, 0.9)
USO_MINIMO, SUBIO = 6, 3
MERCADOS_REGRESO = ("recepciones", "yardas_recepcion", "acarreos", "yardas_carrera")
ESQUEMA = """
CREATE TABLE IF NOT EXISTS picks_fotos(partido TEXT, creado TEXT, datos TEXT, PRIMARY KEY(partido, creado));
CREATE TRIGGER IF NOT EXISTS picks_fijos BEFORE UPDATE ON picks_fotos BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS picks_completos BEFORE DELETE ON picks_fotos BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def leer(nombre):
    return json.loads((AQUI / nombre).read_text(encoding="utf-8"))


class Contexto:
    """Todo lo aprendido hasta hoy: estado del modelo, quién juega en cada equipo y los nombres."""

    qb_habitual, descansa, snaps = {}, frozenset(), {}

    def __init__(self, raiz):
        self.par, self.dist = leer("parametros_jugadores.json"), leer("distribuciones_jugadores.json")
        partidos, filas = pr.cargar_datos(raiz)
        self.estado = pr.recorrer(partidos, filas, {}, self.par["cfg"])[0]
        self.nombres, self.grupo, self.equipo_de, self.equipo, self.ultimo_dia = {}, {}, {}, {}, ""
        jugados = sorted((p for p in partidos if p["margen"] is not None), key=lambda p: p["gameday"])
        for p in jugados:
            for e in (p["home_team"], p["away_team"]):
                lista = filas.get((p["game_id"], e))
                if not lista:
                    continue
                self.ultimo_dia = p["gameday"]
                self.equipo.setdefault(e, []).append(lista)
                for x in lista:
                    pid = x["player_id"]
                    if x.get("season") is not None:  # las filas en cero (solo snaps) traen el nombre abreviado
                        self.nombres[pid] = x["player_display_name"]
                    self.grupo[pid], self.equipo_de[pid] = x.get("position_group"), e
        self.qb_habitual, self.descansa, self.snaps = temporada_actual(partidos, raiz)
        self.atrasado = [p for p in partidos if p["gameday"] > self.ultimo_dia and p["margen"] is not None]
        self.por_nombre = {ajustes.nombre(n): pid for pid, n in self.nombres.items()}

    def temporada_de(self, equipo):
        """Filas del equipo en cada partido de su temporada más reciente (el receso no cuenta como ausencia)."""
        listas = self.equipo.get(equipo, [])
        de = lambda l: next((x["season"] for x in l if x.get("season") is not None), None)
        ultima = de(listas[-1]) if listas else None
        return [l for l in listas if de(l) == ultima]

    def plantilla(self, equipo, qb, fuera):
        previos = [{x["player_id"] for x in lista} for lista in self.equipo.get(equipo, [])[-PARTIDOS_ATRAS:]]
        ids = {i for i in set().union(*previos) if self.equipo_de.get(i) == equipo and (
            i in previos[-1] or sum(i in p for p in previos) * PARTIDOS_ATRAS / len(previos) >= VECES_MINIMAS)}
        if qb:
            ids.add(qb)
        return [{"player_id": i, "position_group": self.grupo.get(i)} for i in sorted(ids)
                if i == qb or ajustes.nombre(self.nombres.get(i, "")) not in fuera]


def regresos(juegos):
    """juegos: las filas del equipo en cada partido de la temporada, en orden. Devuelve
    ({jugador: partidos desde que volvió (0 = sigue fuera)}, {jugador que regresa: [quienes lo suplieron]})."""
    uso = lambda x: (x.get("targets") or 0) + (x.get("carries") or 0)
    por = {}
    for i, lista in enumerate(juegos):
        for x in lista:
            if x.get("position_group") in ("RB", "WR", "TE"):
                por.setdefault(x["player_id"], {})[i] = (uso(x), x["position_group"])
    van, suplentes = {}, {}
    for pid, d in por.items():
        jugados = sorted(d)
        puntos = jugados + [len(juegos)]
        for k in range(len(puntos) - 1, max(len(puntos) - 1 - len(REGRESO), 0), -1):
            if puntos[k] - puntos[k - 1] - 1 < AUSENCIA:
                continue
            antes = jugados[:k][-6:]
            if len(antes) < 3 or sum(d[i][0] for i in antes) / len(antes) < USO_MINIMO:
                break
            van[pid] = len(jugados) - k
            falta = range(puntos[k - 1] + 1, puntos[k])
            suplentes[pid] = []
            for otro, o in por.items():
                con, sin = [o[i][0] for i in antes if i in o], [o[i][0] for i in list(falta)[-4:] if i in o]
                if (otro != pid and len(con) >= 2 and len(sin) >= 2 and o[max(o)][1] == d[antes[-1]][1]
                        and sum(con) / len(con) < sum(d[i][0] for i in antes) / len(antes)  # suplente, no titular
                        and sum(sin) / len(sin) - sum(con) / len(con) >= SUBIO):
                    suplentes[pid].append(otro)
            break
    return van, suplentes


# Contexto medido contra las propias proyecciones de Duela (2021-2026, en dos periodos separados).
VIENTO_FUERTE = 15                     # mph de pronóstico, al aire libre
POR_VIENTO = {"yardas_pase": .87, "pases_completos": .91, "yardas_recepcion": .87, "recepciones": .91}
POR_SUPLENTE = {"yardas_recepcion": .95, "recepciones": .95}
SALTO_SNAPS = .15                      # cambio en su parte de las jugadas: últimos 2 contra los 4 anteriores
POR_SNAPS = {1: {"acarreos": 1.10, "yardas_carrera": 1.10, "yardas_recepcion": 1.06, "recepciones": 1.06},
             -1: {"acarreos": .93, "yardas_carrera": .93}}
DESCANSO = .70                         # semana 18: récord desde el que el equipo puede cuidar titulares


def tendencia(partes):
    """partes: su porción de las jugadas en cada partido que jugó esta temporada. 1 sube, -1 baja, 0 igual."""
    if len(partes) < 5:
        return 0
    antes = partes[-6:-2]
    cambio = sum(partes[-2:]) / 2 - sum(antes) / len(antes)
    return 1 if cambio >= SALTO_SNAPS else -1 if cambio <= -SALTO_SNAPS else 0


def ajustar_contexto(x, viento=None, suplente=False, snaps=0):
    """Ajusta en su lugar la proyección de un jugador."""
    factores = []
    if viento is not None and viento >= VIENTO_FUERTE:
        factores.append(POR_VIENTO)
    if suplente:
        factores.append(POR_SUPLENTE)
    if snaps:
        factores.append(POR_SNAPS[snaps])
    for f in factores:
        for k, v in f.items():
            if k in x:
                x[k] *= v
    if factores and "yardas_carrera_recepcion" in x:
        x["yardas_carrera_recepcion"] = x["yardas_carrera"] + x["yardas_recepcion"]


def temporada_actual(partidos, raiz):
    """(quarterback habitual por equipo, equipos que pueden descansar, porción de jugadas por jugador)."""
    jugados = sorted((p for p in partidos if p["margen"] is not None), key=lambda p: p["gameday"])
    if not jugados:
        return {}, set(), {}
    temporada = jugados[-1]["season"]
    qbs, marca = {}, {}
    for p in jugados:
        if p["season"] != temporada or p["week"] > 18:
            continue
        for e, signo in ((p["home_team"], 1), (p["away_team"], -1)):
            m = signo * p["margen"]
            g, n = marca.get(e, (0, 0))
            marca[e] = (g + (1 if m > 0 else .5 if m == 0 else 0), n + 1)
            q = p["qb"].get(e)
            if q:
                qbs.setdefault(e, []).append(q)
    habitual = {e: max(set(v), key=v.count) for e, v in qbs.items() if len(v) >= 3}
    # 16 jugados = solo falta la semana 18
    descansa = {e for e, (g, n) in marca.items() if n == 16 and g / n >= DESCANSO}
    db = historial.abrir(raiz)
    try:
        db.executescript(ajustes.ESQUEMA)
        filas = db.execute("SELECT week,team,jugador,ofensiva FROM snaps WHERE season=? ORDER BY week",
                           (temporada,)).fetchall()
    finally:
        db.close()
    total = {}
    for semana, equipo, _, n in filas:
        total[semana, equipo] = max(total.get((semana, equipo), 0), n or 0)
    partes = {}
    for semana, equipo, jugador, n in filas:
        if n and total[semana, equipo]:
            partes.setdefault((equipo, jugador), []).append(n / total[semana, equipo])
    return habitual, descansa, partes


def linea_estimada(mercado, historia):
    v = sorted(x[mercado] for x in historia[-10:])
    return int((v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2) + 0.5


# Acarreos "más de": el modelo se pasa con los suplentes y se queda corto con los titulares. Medido en 2023-2025
# (dijo 78 y pasó 69 en suplentes; dijo 76 y pasó 80 en titulares) y confirmado en 2026. Corrección en log-odds.
TITULAR_ACARREOS = 10                  # promedio de acarreos en sus últimos 8 partidos
AJUSTE_ACARREOS = (-0.46, 0.28)        # suplente, titular


def por_rol(p, mercado, lado, historia):
    if mercado != "acarreos" or lado != "más":
        return p
    previos = historia[-8:]
    titular = sum(x["acarreos"] for x in previos) / len(previos) >= TITULAR_ACARREOS
    return aprendizaje.ajustar(p, AJUSTE_ACARREOS[titular])


def candidatos(dist, calibrado, mercado, mu, historia, d=0.0):
    """Alta probabilidad (línea principal o alterna) y diferencias contra el promedio reciente."""
    principal = linea_estimada(mercado, historia)
    salida = []
    for linea in pj.lineas_de_prueba(mercado, historia):
        mas = pj.mas_y_empate(dist, mercado, mu, linea)[0]
        lado, p = ("más", mas) if mas >= 0.5 else ("menos", 1 - mas)
        p = original = por_rol(p, mercado, lado, historia)
        if d:  # corrección aprendida de picks ya calificados
            p = aprendizaje.ajustar(p, d)
        if lado == "menos" and linea != principal:
            continue  # las alternas "menos de" casi no se ofrecen
        seccion = "alta" if ALTA <= p <= TOPE_ALTA else "difiere" if linea == principal and DIFIERE <= p < ALTA else None
        if not seccion:
            continue
        previos = [x[mercado] for x in historia[-10:]]
        salida.append({"mercado": mercado, "linea": linea, "lado": lado, "p": round(p, 3), "p_modelo": round(original, 3), "seccion": seccion,
                       "alterna": linea != principal, "ultimos": previos, "momio_min": round((1 + MARGEN_MOMIO) / p, 2),
                       "historial": [sum((v > linea) == (lado == "más") for v in previos), len(previos)],
                       "calibrado": pj.banda(p) in calibrado.get(mercado, [])})
    return salida


def recortar(lista, cuantos=12, por_jugador=2):
    salida, veces = [], {}
    for seccion in ("alta", "difiere"):
        n = 0
        for c in sorted((x for x in lista if x["seccion"] == seccion),
                        key=lambda x: (not x["calibrado"], x["calidad"], -x["p"])):
            llave = (c["jugador"], seccion)
            if n < cuantos and veces.get(llave, 0) < por_jugador:
                veces[llave], n = veces.get(llave, 0) + 1, n + 1
                salida.append(c)
    return salida


def de_partido(ctx, juego, lesiones_respaldo, cor=None):
    lista, anotadores, jugadores, avisos = [], [], [], []
    calibrado, cor = ctx.par["calibrado"], cor or {}
    for lado, equipo, rival, signo in (("local", juego["local"], juego["visita"], 1),
                                       ("visita", juego["visita"], juego["local"], -1)):
        bajas = (juego.get("bajas") or {}).get(equipo)
        if bajas is None:
            fuera, dudosos = lesiones_respaldo.get(equipo, set()), set()
            if not fuera:
                avisos.append("Sin lista de lesionados de %s: puede aparecer alguien que no juega." % equipo)
        else:
            fuera = {ajustes.nombre(n) for n, _, estado in bajas if estado in FUERA}
            dudosos = {ajustes.nombre(n) for n, _, estado in bajas if estado == "Questionable"}
        anunciado = juego["qb"].get(lado)
        qb = ctx.por_nombre.get(ajustes.nombre(anunciado)) if anunciado else None
        if not qb:
            avisos.append("Sin picks de pase de %s: quarterback sin anunciar o sin historial." % equipo)
        nuevo = bool(qb) and ctx.equipo_de.get(qb) != equipo
        if nuevo:
            avisos.append("OJO: %s aparece como quarterback de %s, pero no ha jugado con ese equipo. Confírmalo antes "
                          "de hacer caso a sus picks y a los de sus receptores." % (anunciado, equipo))
        margen = signo * juego["margen"]
        plantilla = ctx.plantilla(equipo, qb, fuera)
        proy = ctx.estado.proyectar(equipo, rival, plantilla, qb, margen, (juego["total_duela"] + margen) / 2)
        van, suplentes = regresos(ctx.temporada_de(equipo))
        en_plantilla = {x["player_id"] for x in plantilla}
        viento = (juego.get("clima") or {}).get("viento_mph")
        suplente = bool(qb) and ctx.qb_habitual.get(equipo) not in (None, qb)
        if viento is not None and viento >= VIENTO_FUERTE and signo == 1:
            avisos.append("Viento de %.0f mph: Duela baja las yardas y pases de ambos equipos." % viento)
        if suplente:
            avisos.append("%s juega sin su quarterback habitual: Duela baja un poco a sus receptores." % equipo)
        # "sigue fuera" solo cuenta si hay lista de lesionados y está en la plantilla probable: puede volver hoy
        van = {i: n for i, n in van.items() if n or (bajas is not None and i in en_plantilla)}
        espera = {i: "regresa de ausencia" for i in van}
        for i in van:
            for otro in suplentes[i]:
                espera.setdefault(otro, "regresa %s" % ctx.nombres.get(i, "un compañero"))
        if van:
            avisos.append("%s: regresa %s. Sin picks de él ni de quien lo suplía." % (
                equipo, ", ".join(sorted(ctx.nombres.get(i, "") for i in van))))
        if equipo in ctx.descansa:
            avisos.append("%s: es semana 18 y su récord es alto, puede descansar titulares. Sin picks de sus "
                          "jugadores." % equipo)
        for pid, x in proy.items():
            historia = x["base"]
            nombre = ctx.nombres.get(pid)
            if pid in van:  # en vivo, su primer partido o su segundo de vuelta
                f = REGRESO[min(van[pid], len(REGRESO) - 1)]
                for k in MERCADOS_REGRESO:
                    if k in x:
                        x[k] *= f
                x["td"] *= f
            cambio = 0 if pid in espera else tendencia(ctx.snaps.get((equipo, ajustes.nombre(nombre or "")), []))
            ajustar_contexto(x, viento, suplente and pid != qb, cambio)
            if equipo in ctx.descansa:
                espera[pid] = "semana 18: %s puede cuidar titulares" % equipo
            mercados = [k for k in pr.MERCADOS if k in x and pr.cuenta(k, historia)]
            es_anotador = pr.cuenta("anota", historia)
            if not nombre or not (mercados or es_anotador):
                continue
            duda = ajustes.nombre(nombre) in dudosos
            calidad = "C" if duda or (nuevo and pid == qb) or len(historia) < 8 else "A" if len(historia) >= 14 else "B"
            base = {"jugador": nombre, "equipo": equipo, "calidad": calidad, "duda": duda}
            jugadores.append(dict(base, pos=x["pos"], m={k: round(x[k], 2) for k in mercados},
                                  td=round(x["td"], 3) if es_anotador else None, espera=espera.get(pid)))
            if pid in espera:
                continue
            for k in mercados:
                if linea_estimada(k, historia) < 1 and k not in ("td_pase", "intercepciones"):
                    continue
                lista += [dict(c, **base) for c in candidatos(ctx.dist, calibrado, k, x[k], historia, cor.get(k, 0))]
            if es_anotador:
                crudos = pj.anota(ctx.dist, x["td"])
                uno, dos = (aprendizaje.ajustar(p, cor[k]) if k in cor else p
                            for p, k in zip(crudos, ("anota_1", "anota_2")))
                anotadores.append(dict(base, p1=round(uno, 3), p2=round(min(dos, uno), 3),
                                       p1_modelo=round(crudos[0], 3), p2_modelo=round(crudos[1], 3),
                                       cal1=pj.banda(uno) in calibrado.get("anota_1", []),
                                       cal2=pj.banda(dos) in calibrado.get("anota_2", [])))
    return {"lista": recortar(lista), "anotadores": sorted(anotadores, key=lambda a: -a["p1"])[:12],
            "jugadores": jugadores, "avisos": avisos}


def respaldo_lesiones(raiz, juegos):
    """Lesionados del reporte de nflverse, por si ESPN no dio lista."""
    db = historial.abrir(raiz)
    try:
        db.executescript(ajustes.ESQUEMA)
        salida = {}
        for j in juegos:
            for e in (j["local"], j["visita"]):
                p = db.execute("SELECT season,week FROM partidos WHERE home_score IS NULL AND (home_team=? OR "
                               "away_team=?) ORDER BY gameday LIMIT 1", (e, e)).fetchone()
                if p:
                    salida[e] = {n for n, estado in db.execute(
                        "SELECT jugador,estado FROM lesiones WHERE season=? AND week=? AND team=?", (p[0], p[1], e))
                        if estado in FUERA}
        return salida
    finally:
        db.close()


def guardar_fotos(raiz, juegos, picks, ahora):
    db = r.abrir(raiz)
    try:
        db.executescript(ESQUEMA)
        for j in juegos:
            if j["id"] not in picks or ahora >= j["inicio"]:
                continue
            x = picks[j["id"]]
            texto = json.dumps({k: x[k] for k in ("lista", "anotadores", "jugadores")}, sort_keys=True,
                               ensure_ascii=False)
            previa = db.execute("SELECT datos FROM picks_fotos WHERE partido=? ORDER BY creado DESC LIMIT 1",
                                (j["id"],)).fetchone()
            if not previa or previa[0] != texto:
                db.execute("INSERT OR IGNORE INTO picks_fotos VALUES(?,?,?)",
                           (j["id"], ahora.isoformat(timespec="seconds"), texto))
        db.commit()
    finally:
        db.close()


def agregar(datos, raiz, juegos, ahora):
    """Mete los picks en lo que va a docs/nfl.json."""
    cor = {}
    try:  # calificar lo pasado nunca impide mostrar los picks nuevos
        datos["picks_calificados"], cor = aprendizaje.resumen(raiz)
    except Exception as e:
        datos["avisos"].append("Sin calificación de picks: " + str(e)[:100])
    if not juegos:
        return
    ctx = Contexto(raiz)
    lesiones = respaldo_lesiones(raiz, juegos)
    picks = {j["id"]: de_partido(ctx, j, lesiones, cor) for j in juegos
             if ahora < j["inicio"] < ahora + timedelta(days=9)}
    for p in datos["partidos"]:
        if p["id"] in picks:
            p["picks"] = picks[p["id"]]
    datos["jugadores_modelo"] = {"dist": ctx.dist, "calibrado": ctx.par["calibrado"], "correcciones": cor}
    if any(p["gameday"] < (ahora - timedelta(days=2)).date().isoformat() for p in ctx.atrasado):
        datos["avisos"].append("A los datos de jugadores les faltan partidos recientes. Corre Actualizar.cmd.")
    guardar_fotos(raiz, juegos, picks, ahora)
