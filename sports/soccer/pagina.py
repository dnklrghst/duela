"""Soccer S5: arma docs/soccer.json para la pestaña de la página. Solo biblioteca estándar.

Usa los ajustes guardados por Modelo_SOCCER.cmd; no ajusta nada aquí. La página calcula cualquier línea con las
distribuciones que se escriben. En los mercados apagados se muestra el promedio de la liga.
Cada pronóstico hecho antes del partido se guarda como foto que no se puede modificar (para calificar después).
"""
import json
import math
import re
import sys
from datetime import timedelta
from pathlib import Path

from core import parlay, util
from sports.nfl.recolector import fecha as leer_fecha
from sports.soccer import (esquinas as q, historial, jugadores as jg, mercados as s, modelo as m, recolector as r,
                           picks, probabilidad_jugadores as pj, ventaja)
from sports.soccer.ligas import LIGAS, temporada

AQUI = Path(__file__)
HORAS_ATRAS = 3
DIAS_ADELANTE = 7
ALERTA_NIVEL = 0.5     # esquinas de diferencia (total) para avisar que la liga se está saliendo del modelo
ESQUEMA_FOTOS = """
CREATE TABLE IF NOT EXISTS fotos(partido TEXT, visto TEXT, datos TEXT, PRIMARY KEY(partido, visto));
CREATE TRIGGER IF NOT EXISTS fotos_fijas BEFORE UPDATE ON fotos BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS fotos_completas BEFORE DELETE ON fotos BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def corta(dist, n):
    return [round(v, 4) for v in dist[:n]]


def goles(x, y, rho):
    mat = m.matriz(x, y, rho)
    n = len(mat)
    total = [0.0] * (2 * n - 1)
    for i in range(n):
        for j in range(n):
            total[i + j] += mat[i][j]
    return {"total": corta(total, 13), "local": corta([sum(f) for f in mat], 9),
            "visita": corta([sum(mat[i][j] for i in range(n)) for j in range(n)], 9),
            # diferencia de goles (local menos visita) de -10 a 10, para ganador y hándicap
            "margen": [round(s.margen(mat).get(k, 0.0), 4) for k in range(-10, 11)],
            "ambos": round(s.resultado(mat)["ambos"], 4)}


def tarjetas(x, y, r_equipo, r_total):
    return {"total": corta(q.distribucion(x + y, r_total), 16), "local": corta(q.distribucion(x, r_equipo), 11),
            "visita": corta(q.distribucion(y, r_equipo), 11)}


def esquinas(el, ev, r_equipo, r_total):
    return {"total": corta(q.distribucion(el + ev, r_total), 31), "local": corta(q.distribucion(el, r_equipo), 23),
            "visita": corta(q.distribucion(ev, r_equipo), 23)}


def examen(texto):
    """{liga: {mercado: [dijo, pasó]}} de las tablas 'examen' del informe que escriben los evaluadores."""
    nombres, salida, actual = {v[0]: k for k, v in LIGAS.items()}, {}, None
    for renglon in texto.splitlines():
        if not renglon.startswith(" "):
            titulo = renglon.split(":")[0]
            nombre, _, que = titulo.partition(" · ")
            actual = nombres.get(nombre) if que.startswith("examen") else None
            continue
        x = re.match(r"\s+((?:total|equipo) [\d.]+)\s.*?([\d.]+)/\s*([\d.]+)%", renglon)
        if x and actual:
            salida.setdefault(actual, {})[x.group(1)] = [float(x.group(2)), float(x.group(3))]
    return salida


def leer(ruta):
    try:
        return Path(ruta).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def recientes(x, equipo, n=10):
    """Últimos n partidos del equipo, del más nuevo al más viejo: [lo suyo, lo del rival] de goles y esquinas."""
    salida = {}
    for que, lista, campo in (("goles", "hist_goles", "goles"), ("esq", "hist_esq", "esquinas")):
        filas = []
        for p in reversed(x.get(lista, [])):
            if equipo in (p["local"], p["visita"]):
                a, b = ("local", "visita") if p["local"] == equipo else ("visita", "local")
                filas.append([p["%s_%s" % (campo, a)], p["%s_%s" % (campo, b)]])
                if len(filas) == n:
                    break
        salida[que] = filas
    return salida


def preparar_liga(db, liga, par_goles, par_esq, fecha):
    """Todo lo que se sabe de una liga antes de 'fecha': (estado de goles, de esquinas, referencias, nivel)."""
    partidos = [p for p in m.cargar_partidos(db, liga) if p["fecha"] < fecha]
    if not partidos:
        return None
    conf = par_goles["modelo"]
    ref_g = m.referencias(partidos + [dict(partidos[-1], fecha=fecha)])[-1]["liga"]
    _, g = m.recorrer(partidos, conf)
    g.avanzar(temporada(liga, fecha), fecha)
    jugados = {}
    for p in partidos:
        if p["temporada"] >= temporada(liga, fecha) - 1:
            for e in (p["local"], p["visita"]):
                jugados[e] = jugados.get(e, 0) + 1
    salida = {"goles": g, "ref_goles": ref_g, "rho": conf.get("rho", 0.0), "jugados": jugados,
              "ultimo": partidos[-1]["fecha"], "esq": None, "nivel": None, "hist_goles": partidos}
    con = [p for p in q.cargar_partidos(db, liga, conf) if p["fecha"] < fecha]
    if not con or not par_esq:
        return salida
    esperados, estado = q.recorrer(con, par_esq["modelo"])
    ref_e = q.referencias(con + [dict(con[-1], fecha=fecha)], par_esq["equipo_n"])[-1]["liga"]
    estado.avanzar(temporada(liga, fecha), fecha)
    ult = list(zip(con, esperados))[-q.NIVEL_N:]
    salida.update(esq=estado, hist_esq=con, ref_esq=ref_e, par_esq=par_esq, nivel={
        "n": len(ult), "hasta": con[-1]["fecha"],
        "real": round(sum(p["esquinas_local"] + p["esquinas_visita"] for p, _ in ult) / len(ult), 2),
        "modelo": round(sum(sum(x) for _, x in ult) / len(ult), 2)})
    return salida


def preparar_mercados(db, liga, x, par, conf_goles, fecha):
    """Agrega a 'x' los estados de cada mitad y de tarjetas. 'par' es la parte de parametros_mercados.json."""
    for mitad in s.MITADES:
        p = par.get(mitad, {}).get(liga)
        partidos = [j for j in s.cargar_mitad(db, liga, mitad) if j["fecha"] < fecha]
        if not p or not partidos:
            continue
        ref = m.referencias(partidos + [dict(partidos[-1], fecha=fecha)])[-1]["liga"]
        _, estado = m.recorrer(partidos, p["modelo"])
        estado.avanzar(temporada(liga, fecha), fecha)
        x[mitad] = (estado, ref, p["modelo"].get("rho", 0.0))
    p = par.get("tj", {}).get(liga)
    partidos = [j for j in s.cargar_tarjetas(db, liga, conf_goles) if j["fecha"] < fecha]
    if p and partidos:
        _, estado = q.recorrer(partidos, p["modelo"])
        ref = q.referencias(partidos + [dict(partidos[-1], fecha=fecha)], p["equipo_n"], s.PISO_TARJETAS)[-1]["liga"]
        estado.avanzar(temporada(liga, fecha), fecha)
        x["tj"] = (estado, ref, p)


def pronostico(x, local, visita, dia):
    g = x["goles"]
    a, b = g.esperados(local, visita, dia)
    salida = {"goles": [round(a, 2), round(b, 2)], "dg": goles(a, b, x["rho"]),
              "lg": goles(*x["ref_goles"], x["rho"]), "esq": None, "1t": None, "2t": None, "tj": None}
    ventaja = math.log(a / b) - math.log(g.casa.media() / max(g.fuera.media(), 0.2))
    for mitad in s.MITADES:
        if mitad in x:
            estado, ref, rho = x[mitad]
            c, d = estado.esperados(local, visita, dia)
            salida[mitad] = {"goles": [round(c, 2), round(d, 2)], "d": goles(c, d, rho), "l": goles(*ref, rho)}
    if "tj" in x:
        estado, ref, par = x["tj"]
        c, d = estado.esperados(local, visita, ventaja)
        salida["tj"] = {"esperadas": [round(c, 2), round(d, 2)],
                        "d": tarjetas(c, d, par["r_equipo"], par["r_total"]),
                        "l": tarjetas(*ref, par["r_liga"][0], par["r_liga"][1])}
    if x["esq"] is not None:
        par = x["par_esq"]
        c, d = x["esq"].esperados(local, visita, ventaja)
        salida.update(esq=[round(c, 2), round(d, 2)], de=esquinas(c, d, par["r_equipo"], par["r_total"]),
                      le=esquinas(*x["ref_esq"], par["r_liga"][0], par["r_liga"][1]))
    return salida


def previas_de(db, partido):
    """(alineaciones {equipo: ...}, bajas {equipo: [nombres que no juegan]}); vale lo último visto."""
    alineaciones, bajas = {}, {}
    for tipo, equipo, datos in db.execute("SELECT tipo,equipo,datos FROM previas WHERE partido=? ORDER BY visto",
                                          (partido,)):
        if tipo == "alineacion":
            alineaciones[equipo] = json.loads(datos)
        elif tipo == "bajas":
            bajas[equipo] = [n for n, estado in json.loads(datos) if "out" in estado.lower()]
    return alineaciones, bajas


def jugadores_de(libro, live, pid, liga, local, visita, par, par_prob=None):
    alineaciones, bajas = previas_de(live, pid)
    salida = {}
    for lado, equipo, rival in (("local", local, visita), ("visita", visita, local)):
        lista, confirmada = jg.proyectar(libro, liga, equipo, rival, lado == "local", par["stats"], par["activos"],
                                         alineaciones.get(equipo), bajas.get(equipo, ()))
        lista = lista[:18]
        dudosos = []
        fila = live.execute("SELECT datos FROM previas WHERE partido=? AND tipo='bajas' AND equipo=? "
                            "ORDER BY visto DESC LIMIT 1", (pid, equipo)).fetchone()
        if fila:   # en la lista pero no "out": no se sabe si juega
            dudosos = [n for n, estado in json.loads(fila[0]) if "out" not in estado.lower()]
        if par_prob:
            picks.probabilidades(libro, liga, lista, rival, lado == "local", par_prob, par, dudosos)
        salida[lado] = {"conf": confirmada, "fuera": bajas.get(equipo, []), "j": lista}
        if alineaciones.get(equipo):   # las alineaciones vienen de otra fuente: ¿coinciden los nombres?
            titulares = [x[0] for x in alineaciones[equipo].get("titulares", [])]
            conocidos = {jg.llano(x["nombre"]) for x in jg.plantel(libro, liga, equipo)}
            sin = [n for n in titulares if jg.llano(n) not in conocidos]
            if len(sin) > 2:
                salida[lado]["sin_reconocer"] = sin
    return salida


def linea_de(db, partido):
    fila = db.execute("SELECT %s,visto FROM lineas WHERE partido=? ORDER BY visto DESC LIMIT 1" % ",".join(r.CAMPOS),
                      (partido,)).fetchone()
    if not fila:
        return None
    x = dict(zip(r.CAMPOS + ("visto",), fila))

    def dec(a):
        return None if not a else 1 + (a / 100 if a > 0 else 100 / -a)

    a, b = dec(x["precio_over"]), dec(x["precio_under"])
    return {"total": x["total"], "visto": x["visto"],
            "mas": round((1 / a) / (1 / a + 1 / b), 4) if a and b else None}


PARLAY_LINEAS = {"goles": {"total": (1.5, 2.5, 3.5), "equipo": (0.5, 1.5, 2.5)},
                 "esq": {"total": (7.5, 8.5, 9.5, 10.5, 11.5, 12.5), "equipo": (2.5, 3.5, 4.5, 5.5, 6.5)}}
LINEAS_CASA = {"total": (6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 12.5, 13.5), "equipo": (1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5)}
COSA = {"goles": "goles", "esq": "córners"}
# Simulando el parlay 2023-26, los "más de" córners salían unos 3 puntos inflados (dijo 74, pasó 71)
AJUSTE_MAS_CORNERS = 0.03
# Ligas donde la casa no abre córners: no entran al parlay. Vacía la lista cuando vuelvan.
SIN_CORNERS_EN_PARLAY = ("ENG2",)


def respaldo(dist, tipo):
    """(línea más pareja, "más" o "menos", %) de una distribución de córners."""
    mas_de = lambda n: 1 - sum(dist[:int(n) + 1])
    linea = min(LINEAS_CASA[tipo], key=lambda n: abs(mas_de(n) - 0.5))
    x = mas_de(linea)
    return linea, "más" if x >= 0.5 else "menos", round(100 * max(x, 1 - x))


def razones(p, que, quien, linea, lado):
    """Por qué esa pierna: lo que Duela espera, cómo le ha ido últimamente y quién falta."""
    dist = p["dg" if que == "goles" else "de"][quien]
    nombre = "en el partido" if quien == "total" else "de " + p[quien]
    salida = ["Duela espera %.1f %s %s; la línea es %s." % (
        sum(i * x for i, x in enumerate(dist)), COSA[que], nombre, linea)]
    lados = ("local", "visita") if quien == "total" else (quien,)
    for l in lados:
        filas = ((p.get("ult") or {}).get(l) or {}).get(que) or []
        if filas:
            valores = [a + b if quien == "total" else a for a, b in filas if a is not None and b is not None]
            k = sum((v > linea) == (lado == "mas") for v in valores)
            salida.append("%s: habría pegado en %d de sus últimos %d." % (p[l], k, len(valores)))
    for l in lados:
        fuera = ((p.get("jugadores") or {}).get(l) or {}).get("fuera") or []
        if fuera and que == "goles":
            salida.append("Bajas de %s: %s." % (p[l], ", ".join(fuera[:3])))
    return salida


def piernas_de(p, liga, correcciones):
    """Posibles piernas de un partido: goles y córners, del partido o de un equipo. Solo mercados activos.
    Córners: cada pierna lleva además hacia dónde ir en la línea pareja, por si la casa no abre la alterna."""
    if p["nuevos"]:
        return []
    salida = []
    for que, campo, pre in (("goles", "dg", ""), ("esq", "de", "esq ")):
        if not p.get(campo) or (que == "esq" and (liga.get("aviso") or p["liga"] in SIN_CORNERS_EN_PARLAY)):
            continue
        for quien in ("total", "local", "visita"):
            tipo = "total" if quien == "total" else "equipo"
            pareja = respaldo(p[campo][quien], tipo) if que == "esq" else None
            for linea in PARLAY_LINEAS[que][tipo]:
                mercado = "%s %.1f" % (tipo, linea)
                if mercado not in liga.get(que, []):
                    continue
                mas = picks.corregir(min(max(1 - sum(p[campo][quien][:int(linea) + 1]), 0.0), 1.0),
                                     correcciones.get(pre + mercado))
                alto = mas - AJUSTE_MAS_CORNERS if que == "esq" else mas
                for lado, x in (("mas", alto), ("menos", 1 - mas)):
                    sujeto = "Total" if quien == "total" else p[quien]
                    salida.append({"pid": p["id"], "liga": p["liga"], "inicio": p["inicio"], "local": p["local"],
                                   "visita": p["visita"], "que": que, "quien": quien, "linea": linea, "lado": lado,
                                   "p": round(x, 3), "partido": "%s vs %s" % (p["local"], p["visita"]),
                                   "texto": "%s %s de %s %s" % (sujeto, "más" if lado == "mas" else "menos",
                                                               linea, COSA[que])})
                    salida[-1]["porque"] = razones(p, que, quien, linea, lado)
                    if pareja and pareja[0] != linea:
                        salida[-1]["nota"] = "Si no está esa línea: %s de %s (%d%%)" % (pareja[1], pareja[0], pareja[2])
    return salida


def califica_pierna(hist, c):
    juego = ventaja._real(hist, c["liga"], leer_fecha(c["inicio"]), c["local"], c["visita"])
    if not juego:
        return None
    campo = "goles" if c["que"] == "goles" else "esquinas"
    a, b = juego["%s_local" % campo], juego["%s_visita" % campo]
    if a is None or b is None:
        return None
    real = {"total": a + b, "local": a, "visita": b}[c["quien"]]
    return (real > c["linea"]) == (c["lado"] == "mas")


def generar(raiz, ahora):
    par_goles = json.loads(AQUI.with_name("parametros.json").read_text(encoding="utf-8"))
    try:
        par_esq = json.loads(AQUI.with_name("parametros_esquinas.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        par_esq = {"ligas": {}, "activos": {}}
    try:
        par_mk = json.loads(AQUI.with_name("parametros_mercados.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        par_mk = {"ligas": {}, "activos": {}, "examen": {}}
    try:
        par_jug = json.loads(AQUI.with_name("parametros_jugadores.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        par_jug = None
    try:
        par_prob = json.loads(pj.PARAMETROS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        par_prob = None
    conf = dict(picks.AJUSTES, **((util.leer_json(Path(raiz) / "config.json", {}) or {}).get("soccer") or {}))
    try:   # las correcciones aprendidas también cuentan para los candidatos
        medido = ventaja.medir(raiz)[0]
    except Exception:
        medido = None
    live = r.abrir(raiz)
    hist = historial.abrir(raiz)
    avisos, salida, ligas = [], [], {}
    try:
        live.executescript(ESQUEMA_FOTOS + picks.ESQUEMA)
        desde = ahora - timedelta(hours=HORAS_ATRAS)
        juegos = []
        for pid, liga, inicio, local, visita, estado in live.execute(
                "SELECT id,liga,inicio,local,visita,estado FROM partidos"):
            cuando = leer_fecha(inicio)
            if liga in LIGAS and cuando and desde <= cuando <= ahora + timedelta(days=DIAS_ADELANTE) \
                    and estado in ("pre", "in", "final"):
                juegos.append((cuando, liga, pid, local, visita))
        juegos.sort()
        for liga, v in LIGAS.items():
            act_g = par_goles.get("activos", {}).get(liga, [])
            act_e = par_esq.get("activos", {}).get(liga, [])
            ligas[liga] = {"nombre": v[0], "goles": act_g, "esq": act_e, "mk": par_mk["activos"].get(liga, []),
                           "nivel": None, "aviso": None}
            suyos = [j for j in juegos if j[1] == liga]
            dia = max(suyos[0][0] if suyos else ahora, ahora).date().isoformat()
            try:
                x = preparar_liga(hist, liga, par_goles["ligas"][liga], par_esq["ligas"].get(liga), dia)
                if not x:
                    avisos.append("%s: sin historial. Corre Cargar_SOCCER.cmd." % v[0])
                    continue
                ligas[liga].update(ultimo=x["ultimo"], nivel=x["nivel"])
                try:
                    preparar_mercados(hist, liga, x, par_mk["ligas"], par_goles["ligas"][liga]["modelo"], dia)
                except Exception as e:  # mitades y tarjetas no tumban goles ni esquinas
                    avisos.append("%s: sin mitades o tarjetas (%s)." % (v[0], str(e)[:100]))
                n = x["nivel"]
                if n and abs(n["real"] - n["modelo"]) >= ALERTA_NIVEL:
                    ligas[liga]["aviso"] = ("En los últimos %d partidos hubo %.1f esquinas por partido y Duela esperaba "
                                            "%.1f: se está quedando %s." % (n["n"], n["real"], n["modelo"],
                                                                            "corto" if n["real"] > n["modelo"]
                                                                            else "largo"))
                libro = None
                if par_jug and suyos:
                    try:
                        libro = pj.libro_de(hist, liga, dia)
                    except Exception as e:  # los jugadores no tumban lo demás
                        avisos.append("%s: sin jugadores (%s)." % (v[0], str(e)[:100]))
                for cuando, _, pid, local, visita in suyos:
                    p = pronostico(x, local, visita, cuando.date().isoformat())
                    p.update(id=pid, liga=liga, inicio=cuando.isoformat(timespec="minutes"), local=local,
                             visita=visita, linea=linea_de(live, pid),
                             nuevos=[e for e in (local, visita) if x["jugados"].get(e, 0) < 5])
                    p["ult"] = {"local": recientes(x, local), "visita": recientes(x, visita)}
                    p["jug"] = None
                    if libro:
                        try:
                            p["jug"] = jugadores_de(libro, live, pid, liga, local, visita, par_jug, par_prob)
                        except Exception as e:
                            avisos.append("%s: sin jugadores de un partido (%s)." % (v[0], str(e)[:100]))
                    p["cand"], p["bloqueo"], p["cand_jug"], p["anotan"] = [], [], [], []
                    try:   # los candidatos no tumban lo demás
                        p["cand"], p["bloqueo"] = picks.de_equipos(
                            p, ligas[liga], (medido or {}).get("correcciones", {}), conf)
                        if p["jug"] and par_prob:
                            p["cand_jug"], p["anotan"] = picks.de_jugadores(p["jug"], conf)
                        if ahora < cuando:
                            picks.foto(live, pid, {"equipos": p["cand"], "jugadores": p["cand_jug"],
                                                   "anotadores": p["anotan"]}, ahora)
                    except Exception as e:
                        avisos.append("%s: sin candidatos de un partido (%s)." % (v[0], str(e)[:100]))
                    salida.append(p)
                    if ahora < cuando:
                        foto = json.dumps({"goles": p["goles"], "esq": p["esq"], "linea": p["linea"],
                                           "1t": p["1t"] and p["1t"]["goles"], "2t": p["2t"] and p["2t"]["goles"],
                                           "tj": p["tj"] and p["tj"]["esperadas"], "rho": x["rho"],
                                           "activos": act_g + ligas[liga]["mk"]})
                        ultima = live.execute("SELECT datos FROM fotos WHERE partido=? ORDER BY visto DESC LIMIT 1",
                                              (pid,)).fetchone()
                        if not ultima or ultima[0] != foto:
                            live.execute("INSERT OR IGNORE INTO fotos VALUES(?,?,?)",
                                         (pid, ahora.isoformat(timespec="seconds"), foto))
            except Exception as e:  # una liga que falle no detiene a las demás
                avisos.append("%s: no se pudo calcular (%s)." % (v[0], str(e)[:100]))
        del_dia, historial_parlay = None, None
        try:   # el parlay no tumba la página
            opciones = [c for p in salida for c in piernas_de(p, ligas[p["liga"]], (medido or {}).get("correcciones", {}))]
            parlay.guardar(live, ahora, [p["inicio"] for p in salida], opciones)
            del_dia, historial_parlay = parlay.resumen(live, ahora, lambda c: califica_pierna(hist, c))
        except Exception as e:
            avisos.append("Soccer: sin parlay del día (%s)." % str(e)[:100])
        live.commit()
    finally:
        hist.close()
        live.close()
    if not any("ultimo" in x for x in ligas.values()):
        raise ValueError("no hay historial. Corre primero Cargar_SOCCER.cmd")
    datos = {"generado": ahora.isoformat(timespec="seconds"), "avisos": avisos, "ligas": ligas, "partidos": salida,
             "examen_mk": par_mk.get("examen", {}),
             "ventaja": medido, "parlay": del_dia, "parlays_historial": historial_parlay,
             "jug_mercados": {m: [k for k, si in par_prob["usar"][m].items() if si] for m in pj.MODOS}
             if par_prob else None,
             "jug_activos": par_jug["activos"] if par_jug else [],
             "examen_goles": examen(leer(Path(raiz) / "datos" / "soccer_examen.txt")),
             "examen_esq": examen(leer(Path(raiz) / "datos" / "soccer_examen_esquinas.txt"))}
    if medido is None:  # calificar no tumba la página
        avisos.append("Soccer: no se pudieron calificar los pronósticos.")
    util.guardar_json(Path(raiz) / "docs" / "soccer.json", datos)
    return datos


def principal(raiz=util.RAIZ):
    try:
        datos = generar(raiz, util.ahora_utc())
    except Exception as e:
        util.hablar("SOCCER: no se pudo armar la página (%s). Los demás deportes siguen normal." % str(e)[:200])
        return 1
    util.hablar("SOCCER: página con %d partidos." % len(datos["partidos"]))
    for a in datos["avisos"]:
        util.hablar("SOCCER aviso: " + a)
    for p in datos["partidos"]:
        for lado in ("local", "visita"):
            sin = ((p.get("jug") or {}).get(lado) or {}).get("sin_reconocer")
            if sin:
                util.hablar("SOCCER aviso: alineación de %s, nombres sin reconocer: %s" % (p[lado], ", ".join(sin)))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
