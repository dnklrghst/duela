"""Picks de jugador: minutos -> tiros -> eficiencia, simulados juntos (los combinados salen de la misma simulación)."""
import json
import zlib
from pathlib import Path

import numpy as np

from sports.nba import aprendizaje
from sports.nba import modelo as m

# config.json -> "picks" los reemplaza. forma y previo_min se eligieron con 2025-26 y se probaron con 2026-27;
# el resto son supuestos sin calibrar.
CFG = {"simulaciones": 10000, "min_partidos": 8, "minutos_min": 14, "peso_reciente": 0.93, "uso_por_baja": 0.5,
       "prob_faltas": 0.04, "margen_paliza": 18, "margen_momio": 0.05, "causa_min": 3.0, "error_posible": 0.20,
       "cal_casos": 200, "cal_dif": 0.03,
       # escenarios
       "desv_margen": 13.5, "min_titular": 24, "paliza_titular": 0.88, "paliza_banca": 1.12, "faltas_factor": 0.7,
       "prob_limite": 0.3, "limite_factor": 0.75, "dias_regreso": 12, "forma": 12, "forma_reb_ast": 12,
       # promedios de liga y cuánto pesan con poca muestra
       "liga_tiros_min": 0.3, "liga_libres_min": 0.09, "liga_prop3": 0.38, "liga_p3": 0.355, "liga_p2": 0.52,
       "liga_pl": 0.77, "previo_min": 20, "previo_tiros": 20, "previo_aciertos": 60, "previo_libres": 25,
       "previo_rival": 20,
       # filtros
       "alta_min": 0.81, "alta_max": 0.955, "subida_desde": 0.75, "subida_alta": 0.03, "oportunidad_min": 0.55, "rival_causa": 0.05,
       "historial_partidos": 20, "historial_z": 2.0,
       # cambio de rotación: tantos partidos seguidos con esta diferencia de minutos
       "rol_partidos": 3, "rol_dif": 4,
       # regresos: quien faltó al menos ausencia_juegos seguidos y jugaba regreso_min o más. Medido el 1-ene-2027 con
       # 618 regresos de tres temporadas: en el primero juega ~0.8 de lo normal
       "ausencia_juegos": 5, "regreso_juegos": 3, "regreso_min": 22, "regreso_factor": 0.8, "regreso_segundo": 0.75,
       "sustituto_dif": 4,
       # cuánto se acerca la suma de puntos de los jugadores al marcador proyectado (0 nada, 1 todo)
       "ajuste_marcador": 0.5,
       # corrección de minutos (A2, "Todo junto"): ajustada con partidos anteriores al 2025-11-05.
       # Se enciende en config.json: mejoró los picks en Probar_picks_minutos.cmd (28-dic-2026)
       "ajuste_minutos": False,
       "minutos_pesos": {"base": 0.2494, "seguidas_titular": 0.0700, "seguidas_banca": 0.0584, "regreso": -4.4740,
                         "paliza_titular": -0.0821, "paliza_banca": -0.0371, "ultimo": 0.1332, "ultimos3": 0.0819,
                         "ultimos10": 0.3376}}
VERSION_CAL = 5  # una calibración de otra versión del cálculo no cuenta
MERCADOS = {"pts": ("pts",), "reb": ("reb",), "ast": ("ast",), "tri": ("tri",), "pra": ("pts", "reb", "ast"),
            "pr": ("pts", "reb"), "pa": ("pts", "ast"), "ra": ("reb", "ast")}
CALIBRACION = Path(__file__).parent / "calibracion_picks.json"


def historial(db, dia):
    """{id: partidos anteriores a `dia`, del más antiguo al más nuevo}."""
    sale = {}
    for r in db.execute(
            "SELECT j.id,p.dia,j.equipo,p.local,p.visita,j.min,j.pts,j.reb,j.ast,j.triples,t.fgm,t.fga,t.tpa,t.ftm,t.fta,p.id "
            "FROM jugadores j JOIN partidos p ON p.id=j.partido JOIN tiros t ON t.partido=j.partido AND t.id=j.id "
            "WHERE j.min>0 AND p.estado='final' AND p.aviso='' AND p.tipo IN (2,3,5) AND p.dia<? ORDER BY p.dia,p.id",
            (dia.isoformat(),)):
        d = dict(zip("dia eq local visita min pts reb ast tri fgm fga tpa ftm fta pid".split(), r[1:]))
        d["rival"] = d["visita"] if d["eq"] == d["local"] else d["local"]
        sale.setdefault(r[0], []).append(d)
    return sale


def factores_rival(hist, previo=CFG["previo_rival"]):
    """Lo que permite cada equipo frente a la liga, contraído hacia 1 con partidos ficticios."""
    total, juegos = {}, {}
    for filas in hist.values():
        for f in filas[-60:]:
            t = total.setdefault(f["rival"], {"pts": 0, "reb": 0, "ast": 0, "tri": 0})
            for k in t:
                t[k] += f[k]
            juegos.setdefault(f["rival"], set()).add(f["pid"])
    if not total:
        return {}
    por = {e: {k: v / len(juegos[e]) for k, v in t.items()} for e, t in total.items()}
    liga = {k: sum(x[k] for x in por.values()) / len(por) for k in ("pts", "reb", "ast", "tri")}
    return {e: {k: (x[k] / liga[k] * len(juegos[e]) + previo) / (len(juegos[e]) + previo) if liga[k] else 1.0
                for k in liga} for e, x in por.items()}


def cambio_de_rol(mins, media, cfg):
    """Minutos nuevos si los últimos partidos se salieron todos hacia el mismo lado; si no, None."""
    k = cfg["rol_partidos"]
    if len(mins) < k + 8:
        return None
    w = cfg["peso_reciente"] ** np.arange(len(mins) - k - 1, -1, -1)
    dif = mins[-k:] - float(w @ mins[:-k] / w.sum())
    if (dif > cfg["rol_dif"]).all() or (dif < -cfg["rol_dif"]).all():
        return float(mins[-k:].mean())
    return None


def regreso(filas, juegos, eq, temporada, cfg):
    """¿Acaba de volver (o vuelve hoy) de una ausencia larga? None, o {"van": partidos jugados desde que volvió,
    "normal": minutos de antes, "antes": ids de sus últimos partidos antes de faltar}.

    juegos: [(dia, id)] del equipo en orden. Solo cuentan faltas desde `temporada` (el receso no es una lesión)."""
    pos = {g[1]: i for i, g in enumerate(juegos)}
    mios = [f for f in filas if f["eq"] == eq and f["pid"] in pos]
    puntos = [pos[f["pid"]] for f in mios] + [len(juegos)]
    for k in range(len(puntos) - 1, max(len(puntos) - 1 - cfg["regreso_juegos"], 0), -1):
        faltas = juegos[puntos[k - 1] + 1:puntos[k]]
        if sum(g[0] >= temporada for g in faltas) >= cfg["ausencia_juegos"]:
            antes = mios[:k]
            if len(antes) < 8:
                return None
            normal = float(np.median([f["min"] for f in antes[-20:]]))
            if normal < cfg["regreso_min"]:
                return None
            return {"van": len(puntos) - 1 - k, "normal": normal, "antes": {f["pid"] for f in antes[-10:]}}
    return None


def puesto(filas):
    """Grande, base o alero según lo que hace por minuto (no hay posiciones en los datos)."""
    m = sum(f["min"] for f in filas) or 1
    if sum(f.get("reb", 0) for f in filas) / m >= 0.22:
        return "grande"
    return "base" if sum(f.get("ast", 0) for f in filas) / m >= 0.17 else "alero"


def sustitutos_de(hist, ids, vuelta, quien, cfg):
    """Hasta 2 del mismo puesto que subieron más sus minutos respecto a cuando `quien` estaba."""
    suyo = puesto([f for f in hist[quien] if f["pid"] in vuelta["antes"]])
    sube = []
    for j in ids:
        filas = hist.get(j) or []
        con = [f["min"] for f in filas if f["pid"] in vuelta["antes"]]
        if len(con) < 3 or puesto(filas[-20:]) != suyo:
            continue
        dif = np.mean([f["min"] for f in filas[-5:]]) - np.mean(con)
        if dif >= cfg["sustituto_dif"]:
            sube.append((dif, j))
    return [j for _, j in sorted(sube, reverse=True)[:2]]


def datos_minutos(previas, base, seguidas, margen, dia, cfg):
    """Lo que se sabe antes del partido para corregir los minutos. base: minutos proyectados sin corregir."""
    mins = [f["min"] for f in previas[-10:]]
    titular = base >= cfg["min_titular"]
    paliza = max(abs(margen) - 6, 0)
    return {"seguidas_titular": float(seguidas and titular), "seguidas_banca": float(seguidas and not titular),
            "regreso": float((_fecha(dia) - _fecha(previas[-1]["dia"])).days >= cfg["dias_regreso"]),
            "paliza_titular": paliza if titular else 0.0, "paliza_banca": 0.0 if titular else paliza,
            "ultimo": mins[-1] - base, "ultimos3": float(np.mean(mins[-3:])) - base,
            "ultimos10": float(np.mean(mins)) - base}


def minutos_corregidos(filas, base, ajuste, cfg):
    """Minutos esperados con la corrección, o None si no aplica (igual que en la prueba: jugadores con muestra)."""
    if (not ajuste or not cfg.get("ajuste_minutos") or len(filas) < cfg["min_partidos"]
            or np.mean([f["min"] for f in filas[-10:]]) < cfg["minutos_min"]):
        return None
    base = float(np.clip(base, 1, 44))
    d = datos_minutos(filas, base, ajuste["seguidas"], ajuste["margen"], ajuste["dia"], cfg)
    pesos = cfg["minutos_pesos"]
    return float(np.clip(base + pesos["base"] + sum(pesos[k] * v for k, v in d.items()), 1, 44))


def simular(filas, cfg, rng, margen=0.0, ventaja_min=None, uso=None, rival=None, limite=False, ajuste=None, rol=True,
            regresa=None):
    """Devuelve {estadística: arreglo} si el jugador juega. ventaja_min y uso pueden ser arreglos (dudosos)."""
    n = cfg["simulaciones"]
    ult = filas[-30:]
    w = cfg["peso_reciente"] ** np.arange(len(ult) - 1, -1, -1)
    col = lambda k: np.array([f[k] for f in ult], float)
    mins = col("min")
    media = float(w @ mins / w.sum())
    desv = max(2.5, float(np.sqrt(w @ (mins - media) ** 2 / w.sum())))
    nuevo = cambio_de_rol(mins, media, cfg) if rol else None
    if nuevo is not None:
        media = nuevo
    esperado = media + (0 if ventaja_min is None else ventaja_min)
    if regresa:  # vuelve de lesión: sus minutos limitados no son su nuevo rol
        if regresa["van"] == 0:
            esperado, limite, ajuste = cfg["regreso_factor"] * regresa["normal"], False, None
        elif regresa["van"] == 1:
            esperado, limite, ajuste = (esperado + cfg["regreso_segundo"] * regresa["normal"]) / 2, False, None
    mm = np.clip(rng.normal(esperado, desv, n), 1, 44)
    # escenarios: paliza, faltas y regreso con límite
    paliza = np.abs(rng.normal(margen, cfg["desv_margen"], n)) > cfg["margen_paliza"]
    mm = np.where(paliza, mm * (cfg["paliza_titular"] if media >= cfg["min_titular"] else cfg["paliza_banca"]), mm)
    mm = np.where(rng.random(n) < cfg["prob_faltas"], mm * cfg["faltas_factor"], mm)
    corregido = minutos_corregidos(filas, float(np.mean(esperado)), ajuste, cfg)
    if corregido is not None:
        mm = np.clip(mm * (corregido / mm.mean()), 0, 48)
        limite = ajuste["dudoso"]  # el regreso ya va en la corrección
    if limite:
        mm = np.where(rng.random(n) < cfg["prob_limite"], mm * cfg["limite_factor"], mm)
    suma = lambda k: float(w @ col(k))
    minutos = suma("min")
    pm, pt, pa, pf = (cfg[k] for k in ("previo_min", "previo_tiros", "previo_aciertos", "previo_libres"))
    tiros = (suma("fga") + cfg["liga_tiros_min"] * pm) / (minutos + pm)
    libres = (suma("fta") + cfg["liga_libres_min"] * pm) / (minutos + pm)
    prop3 = (suma("tpa") + cfg["liga_prop3"] * pt) / (suma("fga") + pt)
    p3 = (suma("tri") + cfg["liga_p3"] * pa) / (suma("tpa") + pa)
    p2 = (suma("fgm") - suma("tri") + cfg["liga_p2"] * pa) / (suma("fga") - suma("tpa") + pa)
    pl = (suma("ftm") + cfg["liga_pl"] * pf) / (suma("fta") + pf)
    forma = rng.gamma(cfg["forma"], 1 / cfg["forma"], n)  # un mismo "buen o mal día" une las estadísticas
    mult = forma * (1 if uso is None else uso)
    rv = rival or {}
    fga = rng.poisson(tiros * mm * mult * rv.get("pts", 1.0) ** 0.5)
    tpa = rng.binomial(fga, min(prop3, 0.95))
    tri = rng.binomial(tpa, float(np.clip(p3 * rv.get("tri", 1.0), 0, 0.6)))
    dos = rng.binomial(fga - tpa, float(np.clip(p2 * rv.get("pts", 1.0) ** 0.5, 0.2, 0.75)))
    ftm = rng.binomial(rng.poisson(libres * mm * mult), min(pl, 0.95))
    sale = {"min": mm, "tiros": fga, "tri": tri, "pts": 2 * dos + 3 * tri + ftm}
    for k in ("reb", "ast"):
        tasa = suma(k) / minutos
        sale[k] = rng.poisson(tasa * mm * forma * rng.gamma(cfg["forma_reb_ast"], 1 / cfg["forma_reb_ast"], n) * rv.get(k, 1.0))
    return sale


def factor_marcador(suma, objetivo, cfg):
    """Cuánto subir o bajar los tiros del equipo para que sus puntos se acerquen al marcador."""
    if not objetivo or suma <= 0:
        return 1.0
    return float(np.clip((objetivo / suma) ** cfg["ajuste_marcador"], 0.7, 1.3))


def mercados(sim):
    return {k: sum(sim[c] for c in partes) for k, partes in MERCADOS.items()}


def curva(x):
    """(k, s): s[i] = milésimas de P(x > k+i). Sirve para cualquier línea capturada."""
    s = 1 - np.cumsum(np.bincount(x)) / len(x)
    utiles = np.where((s < 0.985) & (s > 0.015))[0]
    if not len(utiles):
        return None
    a, b = max(0, utiles[0] - 1), utiles[-1] + 2
    return {"k": int(a), "s": [int(round(1000 * v)) for v in s[a:b]]}


def subir(p, mercado, cfg):
    """De 75% en adelante Duela se quedaba corta (30-dic-2026: simulación 81.1 dicho y 86.1 real; picks reales 85 y
    90). Devuelve (probabilidad, cuánto se sumó). Triples no: ahí no se quedaba corta."""
    if mercado == "tri" or not cfg["subida_desde"] <= p <= cfg["alta_max"]:
        return p, 0
    s = min(cfg["subida_alta"], cfg["alta_max"] - p)
    return p + s, s


def momio_minimo(p, cfg):
    return round((1 + cfg["margen_momio"]) / p, 2)


def candidatos(x, recientes, cfg):
    """Línea probable (mediana de los últimos 10) y, para alta probabilidad, una línea alterna."""
    med = float(np.median(recientes[-10:]))
    linea = int(med) + 0.5
    mas = float((x > linea).mean())
    lado, p = ("más", mas) if mas >= 0.5 else ("menos", 1 - mas)
    sale = [{"linea": linea, "lado": lado, "p": p, "alterna": False}]
    if med >= 3:
        for L in np.arange(int(med) - 0.5, max(0.0, med * 0.6 - 1), -1.0):  # sin umbrales absurdos
            q = float((x > L).mean())
            if cfg["alta_min"] <= q <= cfg["alta_max"]:
                sale.append({"linea": float(L), "lado": "más", "p": q, "alterna": True})
                break
    return sale


def banda(p):
    return str(int(min(p, 0.999) * 10) * 10)


def calibrada(cal, mercado, p, cfg):
    c = (cal.get(mercado) or {}).get(banda(p))
    return bool(c and c["casos"] >= cfg["cal_casos"] and abs(c["predicho"] - c["real"]) < cfg["cal_dif"])


def reparto_bajas(hist, eq, prob, ids, rng, n, vuelven=None):
    """Minutos y tiros que dejan libres los ausentes, y cómo se reparten. La usan los picks y la calibración."""
    libres_min, libres_tiros, causas = np.zeros(n), np.zeros(n), []
    for j, p in prob.items():
        filas = [f for f in hist.get(j, []) if f["eq"] == eq and f["pid"] in ids]
        v = (vuelven or {}).get(j)
        if v and v["van"] == 0 and p > 0:  # regresa hoy: les quita minutos a los demás
            juega = rng.random(n) < p
            cambio = len(filas) / max(len(ids), 1) - juega
            minutos = CFG["regreso_factor"] * v["normal"]
            previas = [f for f in hist[j] if f["pid"] in v["antes"]]
            libres_min += minutos * cambio
            libres_tiros += minutos * sum(f["fga"] for f in previas) / max(sum(f["min"] for f in previas), 1) * cambio
            if p < 1:
                causas.append(j)
            continue
        if not filas:
            continue
        mj = np.mean([f["min"] for f in filas])
        if mj < 18:  # los suplentes de poco uso no cambian el reparto
            continue
        juega = rng.random(n) < p
        cambio = len(filas) / len(ids) - juega  # contra lo normal reciente: falta (+) o vuelve (-)
        libres_min += mj * cambio
        libres_tiros += np.mean([f["fga"] for f in filas]) * cambio
        if p < 1:
            causas.append(j)
    disp = {j: float(np.mean([f["min"] for f in hist[j][-10:]])) for j, p in prob.items() if p > 0 and hist.get(j)}
    pesos = {j: v * max(40 - v, 0) for j, v in disp.items()}
    total = sum(pesos.values()) or 1
    return libres_min, libres_tiros, causas, disp, {j: v / total for j, v in pesos.items()}


def con_historial(valores, linea, lado, p, cfg):
    """(aciertos, partidos, contradice): ¿cuántas veces se cumplió y es compatible con la probabilidad?"""
    v = [x for x in valores[-cfg["historial_partidos"]:] if x != linea]
    n, k = len(v), sum((x > linea) == (lado == "más") for x in v)
    if n < 8:
        return k, n, False
    return k, n, bool(abs(k - n * p) > cfg["historial_z"] * (n * p * (1 - p)) ** 0.5)


def calidad(n, mins, desv):
    if n < 12 or mins < 20:
        return "C", "muestra chica o pocos minutos"
    if n < 25 or desv > 6:
        return "B", "minutos variables" if desv > 6 else "muestra media"
    return "A", "muestra amplia y minutos estables"


def partido(proy, hist, rival_de, local, visita, bajas, margen, cfg=None, cal=None, puntos=None, ajustes=None):
    """Picks de un partido. `proy` es el Proyector (plantillas e historial de minutos).

    puntos = (local, visita) del marcador proyectado."""
    cfg = dict(CFG, **(cfg or {}))
    if cal is None:
        cal = json.loads(CALIBRACION.read_text(encoding="utf-8")) if CALIBRACION.exists() else {}
    if cal.get("_version") != VERSION_CAL:
        cal = {}
    rng = np.random.default_rng(zlib.crc32(("%s%s%s" % (local, visita, proy.dia)).encode()))
    n = cfg["simulaciones"]
    jugadores, lista, fuera, regresos = [], [], [], []
    evaluados = 0
    pts_l, pts_v = puntos or (None, None)
    for eq, rival, mg, objetivo in ((local, visita, margen, pts_l), (visita, local, -margen, pts_v)):
        estados = {proy_clave(x["jugador"]): x["estado"].lower() for x in bajas.get(eq, [])}
        nombres = proy.plantillas.get(eq, {})
        activos = proy.activos(eq)
        prob = {j: m.PROB_JUGAR.get(estados.get(proy_clave(nombres[j]), ""), 1.0) for j in activos}
        todos = sorted({(f["dia"], f["pid"]) for filas in hist.values() for f in filas if f["eq"] == eq})
        juegos = todos[-10:]
        temporada = "%d-09-01" % (proy.dia.year if proy.dia.month >= 9 else proy.dia.year - 1)
        vuelven = {j: v for j in prob if prob[j] > 0
                   for v in [regreso(hist.get(j, []), todos, eq, temporada, cfg)]
                   # sin reporte de lesiones no se sabe quién vuelve hoy: solo los que ya jugaron
                   if v and (v["van"] > 0 or any(bajas.values()))}
        cambian = {r: sustitutos_de(hist, [j for j in prob if j not in vuelven and prob[j] > 0], v, r, cfg)
                   for r, v in vuelven.items()}
        sustitutos = {j for l in cambian.values() for j in l}
        hoy_vuelve = any(v["van"] == 0 for v in vuelven.values())
        for j, v in vuelven.items():
            regresos.append({"jugador": nombres[j], "equipo": eq, "van": v["van"],
                             "sustitutos": sorted(nombres[s] for s in cambian[j])})
        ids = {g[1] for g in juegos}
        dias_sin = (proy.dia - _fecha(juegos[-1][0])).days if juegos else None
        libres_min, libres_tiros, ausentes, disp, parte = reparto_bajas(hist, eq, prob, ids, rng, n, vuelven)
        causas = [(j, nombres[j]) for j in ausentes]
        previas, sims, suma = {}, {}, 0.0
        for j in prob:
            filas = hist.get(j, [])
            if prob[j] == 0 or j not in disp:
                continue
            extra = libres_min * parte[j]
            uso = 1 + cfg["uso_por_baja"] * np.clip(libres_tiros / 88, 0, 0.4)
            limite = prob[j] < 1 or (proy.dia - _fecha(filas[-1]["dia"])).days >= cfg["dias_regreso"]
            # al arrancar temporada todo el equipo lleva tiempo sin jugar: ahí no se corrige
            ajuste = None if dias_sin is None or dias_sin >= cfg["dias_regreso"] else {
                "seguidas": dias_sin == 1, "margen": mg, "dia": proy.dia.isoformat(), "dudoso": prob[j] < 1}
            previas[j] = (filas, extra, uso, limite, ajuste)
            sims[j] = simular(filas, cfg, rng, mg, extra, uso, rival_de.get(rival), limite, ajuste,
                             not hoy_vuelve, vuelven.get(j))
            recientes = [f["min"] for f in filas if f["eq"] == eq and f["pid"] in ids]
            # los suplentes de poco uso no siempre juegan: cuentan según lo seguido que entran
            juega = 1.0 if recientes and np.mean(recientes) >= 18 else len(recientes) / max(len(ids), 1)
            suma += prob[j] * juega * float(mercados(sims[j])["pts"].mean())
        factor = factor_marcador(suma, objetivo, cfg)
        for j, (filas, extra, uso, limite, ajuste) in previas.items():
            if factor != 1:
                sims[j] = simular(filas, cfg, rng, mg, extra, uso * factor, rival_de.get(rival), limite, ajuste,
                                  not hoy_vuelve, vuelven.get(j))
        for j, nombre in ((j, nombres[j]) for j in prob):
            evaluados += 1
            motivo = ("no juega (%s)" % estados.get(proy_clave(nombre), "out") if prob[j] == 0 else
                      "sin ningún partido con datos" if j not in disp else None)
            if motivo:
                fuera.append([nombre, motivo])
                continue
            filas, extra, uso, limite, _ = previas[j]
            sim = sims[j]
            datos = mercados(sim)
            ganancia = float(extra.mean())
            causa = None
            if causas and ganancia >= cfg["causa_min"]:
                causa = "baja de %s: +%.0f min" % (", ".join(c[1] for c in causas[:2]), ganancia)
            fr = rival_de.get(rival, {})
            prelim = prob[j] < 1 or any(0 < prob[c[0]] < 1 for c in causas)
            q, razon = calidad(len(filas), disp[j], float(np.std([f["min"] for f in filas[-15:]])))
            mins = np.array([f["min"] for f in filas[-30:]], float)
            pesos = cfg["peso_reciente"] ** np.arange(len(mins) - 1, -1, -1)
            nuevo = cambio_de_rol(mins, float(pesos @ mins / pesos.sum()), cfg)
            if nuevo is not None and not hoy_vuelve:
                q = max(q, "B")
                razon = "cambio de rotación: últimos partidos en ~%.0f min" % nuevo
            if limite:
                q, razon = "C", "dudoso o regresa de ausencia"
            if filas[-1]["eq"] != eq:
                q, razon = "C", "cambió de equipo y aún no juega con este"
            if len(filas) < cfg["min_partidos"]:
                q, razon = "C", "solo %d partidos con datos" % len(filas)
            elif disp[j] < cfg["minutos_min"]:
                q, razon = "C", "juega pocos minutos"
            espera = None  # sin picks mientras se acomoda la rotación
            if j in vuelven:
                espera = "regresa de ausencia"
                q, razon = "C", "regresa de ausencia: minutos limitados"
            elif j in sustitutos:
                espera = "regresa " + ", ".join(nombres[r] for r, l in cambian.items() if j in l)
                q, razon = "C", "sus minutos cambian: " + espera
            # partidos de "u" en que faltó el compañero que hoy regresa (para marcarlos en la gráfica)
            marca = None  # "sin" ya se usa abajo
            otro = next((r for r in vuelven if r != j), None)
            if otro:
                con = {f["pid"] for f in hist.get(otro, [])}
                marcas = [int(f["eq"] == eq and f["pid"] not in con) for f in filas[-cfg["historial_partidos"]:]]
                if any(marcas[-10:]):
                    marca = {"quien": nombres[otro], "m": marcas}
            curvas = {}
            for k, x in datos.items():
                previos = [sum(f[c] for c in MERCADOS[k]) for f in filas]
                if np.median(previos[-10:]) < 1:
                    continue
                c = curva(x)
                if not c:
                    continue
                curvas[k] = dict(c, m=round(float(x.mean()), 2), u=previos[-cfg["historial_partidos"]:])
                # causa medida: la baja (minutos) o el rival (lo que permite)
                por_rival = [(s, fr.get(s, 1.0)) for s in MERCADOS[k] if abs(fr.get(s, 1.0) - 1) >= cfg["rival_causa"]]
                con_el = {g["pid"] for g in hist.get(causas[0][0], [])} if causas else set()
                sin = [sum(f[s] for s in MERCADOS[k]) for f in filas[-60:] if causas and f["pid"] not in con_el]
                motivo_k = causa
                if motivo_k and len(sin) >= 5:
                    motivo_k += "; sin él promedió %.1f en %d partidos" % (np.mean(sin), len(sin))
                if not motivo_k and por_rival:
                    motivo_k = "rival permite %+.0f%%" % (100 * (por_rival[0][1] - 1))
                for cd in [] if espera else candidatos(x, previos, cfg):
                    p = cd["p"]
                    d = (ajustes or {}).get(k)  # corrección aprendida de picks ya calificados
                    if d:
                        p = aprendizaje.ajustar(p, d)
                    # prueba 30-dic-2026: en "más de" triples prometía 58.9% y pasaba 55.2% (558 casos)
                    if k == "tri" and cd["lado"] == "más" and 0.55 <= p < 0.75:
                        p -= 0.037
                    p, subida = subir(p, k, cfg) if not d else (p, 0)  # con corrección aprendida no se suma otra
                    mo = momio_minimo(p, cfg)
                    seccion = "alta" if cfg["alta_min"] <= p <= cfg["alta_max"] else "oportunidad" if mo > 1.30 else None
                    if not seccion or (seccion == "alta" and q == "C"):
                        continue
                    if seccion == "oportunidad" and (not motivo_k or p < cfg["oportunidad_min"] or (causa is None and (
                            cd["lado"] == "más") != (por_rival[0][1] > 1))):
                        continue
                    k_h, n_h, contra = con_historial(previos, cd["linea"], cd["lado"], p, cfg)
                    if seccion == "alta" and contra and k_h < n_h * p:
                        continue  # el historial reciente la cumplió claramente menos
                    necesita = (int(cd["linea"]) + 1) / max(float(x.mean() / sim["min"].mean()), 1e-9)
                    tiros = necesita * float(sim["tiros"].mean() / sim["min"].mean())
                    permite = sum(fr.get(s, 1.0) for s in MERCADOS[k]) / len(MERCADOS[k])
                    lista.append(dict(cd, rival=int(round(100 * (permite - 1))), historial=[k_h, n_h], contradice=contra, necesita_min=round(necesita),
                                      necesita_tiros=round(tiros) if {"pts", "tri"} & set(MERCADOS[k]) else None,
                                      p=round(p, 3), p_modelo=round(cd["p"], 3), jugador=nombre, equipo=eq, mercado=k, momio_min=mo,
                                      seccion=seccion, calidad=q, razon=razon, causa=motivo_k, preliminar=prelim,
                                      calibrado=calibrada(cal, k, p, cfg), subida=round(subida, 3)))
            if curvas:
                jugadores.append({"jugador": nombre, "equipo": eq, "min": round(float(sim["min"].mean()), 1),
                                  "tiros": round(float(sim["tiros"].mean()), 1), "calidad": q, "razon": razon,
                                  # contra quién fue cada partido de "u" ("@" = de visita)
                                  "rivales": [("@" if f.get("eq") == f.get("visita") else "") + (f.get("rival") or "")
                                              for f in filas[-cfg["historial_partidos"]:]],
                                  "preliminar": prelim, "curvas": curvas, "espera": espera, "sin": marca,
                                  "cal": {k: [b for b, c in cal.get(k, {}).items() if c["casos"] >= cfg["cal_casos"]
                                              and abs(c["predicho"] - c["real"]) < cfg["cal_dif"]] for k in curvas}})
    lista.sort(key=lambda c: (c["calidad"], -c["p"]))
    topes, visibles = {}, []
    for c in lista:
        llave = (c["jugador"], c["seccion"])
        if topes.get(llave, 0) < 2:
            topes[llave] = topes.get(llave, 0) + 1
            visibles.append(c)
    visibles = [c for s in ("alta", "oportunidad") for c in [v for v in visibles if v["seccion"] == s][:12]]
    return {"lista": visibles, "jugadores": jugadores, "regresos": regresos,
            "embudo": {"evaluados": evaluados, "descartados": fuera, "candidatos": len(visibles)},
            "error_posible": cfg["error_posible"], "margen_momio": cfg["margen_momio"],
            "historial_z": cfg["historial_z"],
            "subida": [cfg["subida_desde"], cfg["subida_alta"], cfg["alta_max"]]}


def _fecha(texto):
    from datetime import date
    return date.fromisoformat(texto)


def proy_clave(nombre):
    from sports.nba.proyeccion import clave
    return clave(nombre)
