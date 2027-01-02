"""NHL H4: escribe docs/nhl.json, lo que lee la pestaña NHL. Lo llama Actualizar.cmd antes de subir.

No usa internet. Lee el historial (Cargar_NHL.cmd) y lo que guardó el recolector, y usa el modelo de H2 y los
mercados de H3 sin cambiarlos. Deja calculada cada combinación de porteros, así la página no repite el modelo.
El archivo es público: nunca lleva momios del usuario ni nombres de casas.
Guarda una "foto" de cada pronóstico antes del partido (no se puede modificar ni borrar) para medirlo en H8.
"""
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

from core import parlay, util
from sports.nhl import evaluar as ev, examen_mercados as ex, historial, mercados as me, modelo as m
from sports.nhl import recolector as r

HORAS_ATRAS = 6       # un partido ya empezado se sigue mostrando este rato
PORTEROS_MAX = 3      # porteros por equipo que se pueden elegir
TIROS_MIN = 1         # un portero sin tiros recibidos no tiene nivel
AJUSTES = {"margen_momio": 0.05, "dif_error": 0.2, "alerta_mercado": 0.12, "dias_historial_viejo": 3,
           "goles_min": 1.8, "goles_max": 5.0, "pick_min": 0.70, "pick_max": 0.92, "picks_por_partido": 10}   # se pueden cambiar en config.json, apartado "nhl"
INFORME = Path(__file__).with_name("INFORME_MERCADOS.md")

ESQUEMA_FOTOS = """
CREATE TABLE IF NOT EXISTS fotos(partido TEXT, visto TEXT, datos TEXT, PRIMARY KEY(partido, visto));
CREATE TRIGGER IF NOT EXISTS fotos_fijas BEFORE UPDATE ON fotos BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS fotos_completas BEFORE DELETE ON fotos BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def ajustes_de(raiz):
    cfg = util.leer_json(Path(raiz) / "config.json", {}) or {}
    return dict(AJUSTES, **(cfg.get("nhl") or {}))


def dia_este(cuando):
    """Fecha del partido como la usa el historial (hora del este de EE. UU.)."""
    return (cuando + timedelta(hours=r.horario_este(cuando.replace(tzinfo=None)))).date()


# ---------------------------------------------------------------- lo que guardó el recolector
def decimal(americano):
    if not americano:
        return None
    return round(1 + (americano / 100 if americano > 0 else 100 / -americano), 3)


def sin_margen(a, b):
    """Probabilidad del primer lado según dos momios decimales, quitando el margen."""
    if not a or not b:
        return None
    return round((1 / a) / (1 / a + 1 / b), 4)


def linea_de(db, partido):
    fila = db.execute("SELECT %s,visto FROM lineas WHERE partido=? ORDER BY visto DESC LIMIT 1" % ",".join(r.CAMPOS),
                      (partido,)).fetchone()
    if not fila:
        return None
    x = dict(zip(r.CAMPOS + ("visto",), fila))
    ml = [decimal(x["ml_local"]), decimal(x["ml_visita"])]
    puck = [decimal(x["precio_spread_local"]), decimal(x["precio_spread_visita"])]
    total = [decimal(x["precio_over"]), decimal(x["precio_under"])]
    return {"visto": x["visto"], "puck": x["spread_local"], "total": x["total"],
            "momios": {"ml": ml, "puck": puck, "total": total},
            "prob": {"ml": sin_margen(*ml), "puck": sin_margen(*puck), "total": sin_margen(*total)}}


def previas_de(db, partido):
    """(porteros probables {equipo: [nombre, estado]}, bajas {equipo: lista}); vale lo último visto."""
    porteros, bajas = {}, {}
    for tipo, equipo, datos in db.execute("SELECT tipo,equipo,datos FROM previas WHERE partido=? ORDER BY visto",
                                          (partido,)):
        (porteros if tipo == "portero" else bajas)[equipo] = json.loads(datos)
    return porteros, bajas


def proximos(db, ahora):
    salida = []
    for pid, tipo, texto, local, visita, estado in db.execute(
            "SELECT id,tipo,inicio,local,visita,estado FROM partidos"):
        inicio = r.fecha(texto)
        if tipo == "PRE" or estado == "final" or inicio is None:
            continue
        if ahora - timedelta(hours=HORAS_ATRAS) < inicio < ahora + timedelta(days=r.DIAS_ADELANTE + 1):
            salida.append({"id": pid, "inicio": inicio, "local": local, "visita": visita})
    return sorted(salida, key=lambda p: (p["inicio"], p["id"]))


# ---------------------------------------------------------------- porteros
def plano(nombre):
    sin = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z ]", " ", sin.lower().replace("'", "")).split())


def mismo(corto, completo):
    """'J. Swayman' (historial) contra 'Jeremy Swayman' (ESPN)."""
    a, b = plano(corto), plano(completo)
    if not a or not b:
        return False
    inicial, _, apellido = a.partition(" ")
    return bool(apellido) and b[0] == inicial[0] and b.endswith(" " + apellido)


def porteros_de(db, temporada):
    """{equipo: [porteros]} según su último equipo, con aperturas y atajadas de esta temporada y la anterior."""
    todos = {}
    for pid, nombre, equipo, fecha, season, titular, tiros, atajadas in db.execute(
            "SELECT player_id,nombre,equipo,fecha,season,titular,tiros,atajadas FROM porteros "
            "WHERE season>=? ORDER BY fecha", (temporada - 1,)):
        x = todos.setdefault(pid, {"id": pid, "aperturas": 0, "tiros": 0, "atajadas": 0, "ultimo": ""})
        x["nombre"], x["equipo"] = nombre, equipo
        if season == temporada:
            x["aperturas"] += titular or 0
            x["tiros"] += tiros or 0
            x["atajadas"] += atajadas or 0
        if titular:
            x["ultimo"] = fecha
    salida = {}
    for x in todos.values():
        salida.setdefault(x["equipo"], []).append(x)
    for lista in salida.values():
        lista.sort(key=lambda x: (x["aperturas"], x["ultimo"]), reverse=True)
    return salida


def opciones_portero(equipo, plantillas, probable, bajas):
    """(lista para elegir, índice elegido, aviso). La posición 0 siempre es 'el habitual' (sin portero dado)."""
    lista = [x for x in plantillas.get(equipo, []) if x["tiros"] >= TIROS_MIN]
    nombre, estado = (str(x or "") for x in (probable or ["", ""])[:2])
    hallado, aviso = None, None
    if nombre:
        hallado = next((x for x in plantillas.get(equipo, []) if mismo(x["nombre"], nombre)), None)
        if hallado is None:  # recién llegado de otro equipo
            otros = [x for p in plantillas.values() for x in p if mismo(x["nombre"], nombre)]
            hallado = otros[0] if len(otros) == 1 else None
        if hallado is None:
            aviso = "No tengo historial del portero anunciado de %s (%s)." % (equipo, nombre)
    elegibles = lista[:PORTEROS_MAX]
    if hallado is not None and hallado not in elegibles:
        elegibles = [hallado] + elegibles
    fuera = [b[0] for b in bajas if b[2].lower() != "day-to-day"]
    opciones = [{"id": None, "nombre": "El habitual"}]
    for x in elegibles:
        opciones.append({"id": x["id"], "nombre": x["nombre"], "aperturas": x["aperturas"],
                         "atajadas": round(x["atajadas"] / x["tiros"], 4) if x["tiros"] else None,
                         "baja": any(mismo(x["nombre"], n) for n in fuera)})
    confirmado = "confirm" in estado.lower() and "unconfirm" not in estado.lower()
    indice = 0
    if confirmado and hallado is not None:
        indice = [o["id"] for o in opciones].index(hallado["id"])
    anunciado = {"nombre": nombre, "confirmado": confirmado,
                 "indice": [o["id"] for o in opciones].index(hallado["id"]) if hallado else None} if nombre else None
    return opciones, indice, anunciado, aviso


# ---------------------------------------------------------------- el modelo
def preparar(partidos, juegos, par, corte, temporada):
    """(entradas de cada partido por jugarse, estado del modelo al día)."""
    nuevos = [{"id": "n:" + j["id"], "season": temporada, "fecha": corte, "local": j["local"], "visita": j["visita"],
               "titular": [None, None], "porteros": [], "tiros": None, "vacia": (0, 0), "final": "REG",
               "marcador": (0, 0), "reg": (0, 0), "periodos": {1: (0, 0), 2: (0, 0), 3: (0, 0)}} for j in juegos]
    todo = me.entradas(partidos + nuevos, par)  # los nuevos van juntos: ninguno "aprende" de otro
    estado = m.recorrer(partidos, par["modelo"])[1]
    estado.nueva_temporada(temporada)
    return {j["id"]: todo["n:" + j["id"]] for j in juegos}, estado


def calcular(entrada, x, ajustes, activos):
    """Una combinación de porteros. x = estado.proyectar(...). Solo salen los mercados activos."""
    d = me.partido(dict(entrada, dif=x["reg"][0] - x["reg"][1], extra_local=x["extra_local"]), ajustes["factores"])
    probs = me.probabilidades(d)
    redondos = lambda par: [round(v, 4) for v in par]
    return {"goles": redondos(me.esperados(d["final"])), "periodos": [redondos(me.esperados(t)) for t in d["periodos"]],
            "p": [redondos(probs[n]) if len(probs[n]) == 3 else round(probs[n][0], 4) for n in activos]}


def alarmas(juego, base, linea, conf):
    """Regla 9: avisos antes de publicar."""
    salida = []
    if not all(conf["goles_min"] <= g <= conf["goles_max"] for g in base["goles"]):
        salida.append("Goles esperados fuera de lo normal: no confíes en este pronóstico.")
    mercado = linea and linea["prob"]["ml"]
    if mercado is not None and juego["ml"] is not None and abs(juego["ml"] - mercado) >= conf["alerta_mercado"]:
        salida.append("OJO: Duela difiere mucho de la línea; casi seguro hay algo que Duela no sabe.")
    return salida


# ---------------------------------------------------------------- el examen (cifras del informe de H3)
def examen(texto):
    """{"examen": {mercado: fila}, "nuevos": {...}} leído de INFORME_MERCADOS.md."""
    salida, actual = {"examen": {}, "nuevos": {}}, None
    fila = re.compile(r"^(\S+)\s+([\d.]+) /\s+([\d.]+)\s+([\d.]+)/([\d.]+)")
    for linea in texto.splitlines():
        if linea.startswith("Examen 20"):
            actual = "examen"
        elif linea.startswith("Partidos nuevos"):
            actual = "nuevos"
        x = fila.match(linea)
        if x and actual:
            salida[actual][x.group(1)] = {"dijo": float(x.group(2)), "paso": float(x.group(3)),
                                          "gana": float(x.group(4)) < float(x.group(5)),
                                          "calibrado": "(sin calibrar)" not in linea}
    return salida


def vigilar(tablas, activos):
    """Mercados activos que en los partidos nuevos no ganan a la liga o no salen calibrados."""
    return [n for n in activos if n in tablas["nuevos"]
            and not (tablas["nuevos"][n]["gana"] and tablas["nuevos"][n]["calibrado"])]


# ---------------------------------------------------------------- fotos
def foto(db, partido, datos, ahora):
    """Guarda el pronóstico solo si cambió. Devuelve cuántos partidos tienen foto."""
    texto = json.dumps(datos, ensure_ascii=False, sort_keys=True)
    ultima = db.execute("SELECT datos FROM fotos WHERE partido=? ORDER BY visto DESC LIMIT 1", (partido,)).fetchone()
    if not ultima or ultima[0] != texto:
        db.execute("INSERT OR IGNORE INTO fotos VALUES(?,?,?)", (partido, ahora.isoformat(timespec="seconds"), texto))


# ---------------------------------------------------------------- la página
PISO_PARLAY = 1.30   # momio aproximado mínimo de cada pierna


def razones(partido, lado, linea, menos, jugados):
    """Por qué esa pierna: goles esperados, cómo le ha ido al equipo y contra qué portero."""
    otro = "visita" if lado == "local" else "local"
    equipo, lados = partido[lado], partido["porteros"]
    combo = partido["combos"][lados["local"]["elegido"]][lados["visita"]["elegido"]]
    salida = []
    if combo.get("goles"):
        salida.append("Duela espera %.1f goles de %s; la línea es %s." % (
            combo["goles"][0 if lado == "local" else 1], equipo, linea))
    suyos = [p["reg"][0 if p["local"] == equipo else 1] for p in jugados
             if p.get("reg") and equipo in (p["local"], p["visita"])][-10:]
    if suyos:
        k = sum((x < float(linea)) if menos else (x > float(linea)) for x in suyos)
        salida.append("En sus últimos %d partidos habría pegado %d (sin contar tiempo extra)." % (len(suyos), k))
    rival = lados[otro]
    portero = rival["opciones"][rival["elegido"]]
    anunciado = rival.get("anunciado")
    if anunciado:
        estado = "confirmado" if anunciado["confirmado"] else "sin confirmar"
        ataja = portero.get("atajadas") if portero.get("nombre") == anunciado["nombre"] else None
        salida.append("Portero rival: %s, %s%s." % (
            anunciado["nombre"], estado, ", ataja %.1f%%" % (100 * ataja) if ataja else ""))
    else:
        salida.append("Portero rival sin anunciar.")
    return salida, {"equipo": partido[otro], "nombre": anunciado["nombre"] if anunciado else None,
                    "confirmado": bool(anunciado and anunciado["confirmado"])}


def piernas_parlay(partido, activos, vigilados, jugados=()):
    """Goles por equipo (2.5 y 3.5) de un partido, con los porteros que la página elige."""
    lados = partido["porteros"]
    p = partido["combos"][lados["local"]["elegido"]][lados["visita"]["elegido"]]["p"]
    salida = []
    for lado in ("visita", "local"):
        for linea in ("2.5", "3.5"):
            k = "%s_%s" % (lado, linea)
            if k not in activos or k in vigilados:
                continue
            mas = p[activos.index(k)]
            for i, x in enumerate((mas, 1 - mas)):
                salida.append({"pid": partido["id"], "inicio": partido["inicio"], "local": partido["local"],
                               "visita": partido["visita"], "mercado": k, "lado": i, "p": round(x, 3),
                               "partido": "%s @ %s" % (partido["visita"], partido["local"]),
                               "texto": "%s %s de %s goles" % (partido[lado], "menos" if i else "más", linea)})
                salida[-1]["porque"], salida[-1]["portero"] = razones(partido, lado, linea, i, jugados)
    return salida


def parlay_del_dia(raiz, live, ahora, salida, activos, vigilados):
    """(parlay de hoy, historial): lo guarda antes de los partidos y califica los ya jugados."""
    db = historial.abrir(raiz)
    try:
        terminados = m.cargar_partidos(db)
    finally:
        db.close()
    opciones = [c for p in salida for c in piernas_parlay(p, activos, vigilados, terminados)]
    parlay.guardar(live, ahora, [p["inicio"] for p in salida], opciones, PISO_PARLAY)
    jugados = {(p["fecha"], p["local"], p["visita"]): p for p in terminados if len(p["periodos"]) == 3}

    def califica(c):
        juego = jugados.get((dia_este(r.fecha(c["inicio"])).isoformat(), c["local"], c["visita"]))
        return None if not juego else me.pasado(juego)[c["mercado"]] == c["lado"]

    return parlay.resumen(live, ahora, califica)


def generar(raiz, ahora):
    conf = ajustes_de(raiz)
    par = json.loads(ev.PARAMETROS.read_text(encoding="utf-8"))
    ajustes = json.loads(ex.PARAMETROS.read_text(encoding="utf-8"))
    activos = [n for n, v in ajustes["usar"].items() if v == "Modelo"]
    db = historial.abrir(raiz)
    try:
        if ev.faltantes(db):
            raise ValueError("falta historial o está a medias. Corre primero Cargar_NHL.cmd")
        partidos = [p for p in m.cargar_partidos(db) if len(p["periodos"]) == 3]
        temporada = historial.temporada_actual(dia_este(ahora))
        plantillas = porteros_de(db, temporada)
        # primer partido del calendario ya pasado y sin resultado: en un descanso de la liga no hay ninguno
        falta = db.execute("SELECT MIN(fecha) FROM partidos WHERE estado<>'final' AND fecha>? AND fecha<?",
                           (partidos[-1]["fecha"], dia_este(ahora).isoformat())).fetchone()[0]
        jug, sin_jugadores = None, None
        try:   # si fallan los jugadores, los partidos salen igual
            from sports.nhl import picks, proyecciones
            jug = picks.preparar(proyecciones.cargar(db))
        except Exception as e:
            sin_jugadores = str(e)[:150]
    finally:
        db.close()

    avisos, salida = [], []
    medido, correcciones = None, {}
    try:   # calificar y aprender nunca debe impedir publicar
        from sports.nhl import ventaja
        medido, correcciones = ventaja.medir(raiz)
    except Exception as e:
        avisos.append("No se pudieron calificar los pronósticos (%s)." % str(e)[:150])
    if sin_jugadores:
        avisos.append("No se pudieron calcular los jugadores (%s)." % sin_jugadores)
    ultimo = partidos[-1]["fecha"]
    if falta and (dia_este(ahora) - date.fromisoformat(falta)).days > conf["dias_historial_viejo"]:
        avisos.append("El historial llega hasta el %s. Corre Cargar_NHL.cmd y luego Actualizar.cmd "
                      "(la fuente a veces se atrasa unos días)." % ultimo)

    live = r.abrir(raiz)
    try:
        live.executescript(ESQUEMA_FOTOS)
        if jug:
            live.executescript(picks.ESQUEMA)
        juegos = proximos(live, ahora)
        if juegos:
            corte = max(dia_este(ahora), date.fromisoformat(ultimo) + timedelta(days=1)).isoformat()
            entradas, estado = preparar(partidos, juegos, par, corte, temporada)
            conocidos = {p[k] for p in partidos for k in ("local", "visita")}
            # días en que juega cada equipo, para saber si viene de jugar la noche anterior
            agenda = {(p[k], p["fecha"]) for p in partidos[-200:] for k in ("local", "visita")}
            for texto, local, visita in live.execute("SELECT inicio,local,visita FROM partidos WHERE tipo<>'PRE'"):
                cuando = r.fecha(texto)
                if cuando:
                    agenda |= {(local, dia_este(cuando).isoformat()), (visita, dia_este(cuando).isoformat())}
        for j in juegos:
            dia = dia_este(j["inicio"])
            ayer = (dia - timedelta(days=1)).isoformat()
            seguidos = [e for e in (j["visita"], j["local"]) if (e, ayer) in agenda]
            for e in (j["local"], j["visita"]):
                estado.ultimo[e] = ayer if e in seguidos else None
            probables, bajas = previas_de(live, j["id"])
            linea = linea_de(live, j["id"])
            notas, lados = [], {}
            for lado, equipo in (("local", j["local"]), ("visita", j["visita"])):
                ops, elegido, anunciado, aviso = opciones_portero(equipo, plantillas, probables.get(equipo),
                                                                  bajas.get(equipo, []))
                lados[lado] = {"opciones": ops, "elegido": elegido, "anunciado": anunciado}
                if aviso:
                    notas.append(aviso)
                if equipo not in conocidos:
                    notas.append("Sin historial de %s: Duela lo trata como un equipo promedio." % equipo)
            entrada = entradas[j["id"]]
            combos = []
            for pl in lados["local"]["opciones"]:
                fila = []
                for pv in lados["visita"]["opciones"]:
                    x = estado.proyectar(j["local"], j["visita"], dia.isoformat(), (pl["id"], pv["id"]))
                    fila.append(calcular(entrada, x, ajustes, activos))
                combos.append(fila)
            base = combos[0][0]
            elegida = combos[lados["local"]["elegido"]][lados["visita"]["elegido"]]
            ml = elegida["p"][activos.index("moneyline")] if "moneyline" in activos else None
            notas += alarmas({"ml": ml}, elegida, linea, conf)
            salida.append({"id": j["id"], "inicio": j["inicio"].isoformat(timespec="minutes"), "local": j["local"],
                           "visita": j["visita"], "porteros": lados, "seguidos": seguidos,
                           "bajas": {e: bajas[e] for e in (j["visita"], j["local"]) if e in bajas},
                           "linea": linea, "combos": combos, "avisos": notas})
            jugadores = None
            if jug:
                try:
                    jugadores = picks.de_partido(*jug, j, lados, bajas, conf, correcciones)
                    salida[-1]["jugadores"] = jugadores
                    if ahora < j["inicio"]:
                        picks.foto(live, j["id"], jugadores, ahora)
                except Exception as e:
                    notas.append("No se pudieron calcular los jugadores (%s)." % str(e)[:100])
            if ahora < j["inicio"]:
                foto(live, j["id"], {"porteros": [lados[x]["opciones"][lados[x]["elegido"]]["id"]
                                                  for x in ("local", "visita")],
                                     "goles": elegida["goles"], "p": dict(zip(activos, elegida["p"])),
                                     "p_base": dict(zip(activos, base["p"])), "linea": linea}, ahora)
        live.commit()
        # la corrección se aplica después de guardar las fotos, que se quedan sin corregir
        for partido in salida:
            for fila in partido["combos"]:
                for c in fila:
                    c["p"] = [p if isinstance(p, list) else round(ventaja.corregir(p, correcciones[n]), 4)
                              if n in correcciones else p for n, p in zip(activos, c["p"])]
        fotografiados = live.execute("SELECT COUNT(DISTINCT partido) FROM fotos").fetchone()[0]
        try:
            tablas = examen(INFORME.read_text(encoding="utf-8"))
        except OSError:
            tablas = {"examen": {}, "nuevos": {}}
        del_dia, historial_parlay = None, None
        try:   # el parlay no tumba la página
            del_dia, historial_parlay = parlay_del_dia(raiz, live, ahora, salida, activos, vigilar(tablas, activos))
            live.commit()
        except Exception as e:
            avisos.append("NHL: sin parlay del día (%s)." % str(e)[:100])
    finally:
        live.close()

    datos = {"generado": ahora.isoformat(timespec="seconds"), "historial": ultimo, "avisos": avisos,
             "ajustes": conf, "activos": activos, "liga": ajustes["liga"], "vigilar": vigilar(tablas, activos),
             "calibradas": picks.calibradas(jug[2]) if jug else {},
             "examen": tablas, "fotografiados": fotografiados, "ventaja": medido, "partidos": salida,
             "parlay": del_dia, "parlays_historial": historial_parlay}
    util.guardar_json(Path(raiz) / "docs" / "nhl.json", datos)
    return datos


def principal(raiz=util.RAIZ):
    try:
        datos = generar(raiz, util.ahora_utc())
    except Exception as e:
        util.hablar("NHL: no se pudo armar la página (" + str(e)[:200] + "). La NBA y la NFL siguen normal.")
        return 1
    util.hablar("NHL: página con %d partidos." % len(datos["partidos"]))
    for a in datos["avisos"]:
        util.hablar("NHL aviso: " + a)
    return 0


if __name__ == "__main__":
    sys.exit(principal())
