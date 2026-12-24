"""Picks de jugador: minutos -> tiros -> eficiencia, simulados juntos (los combinados salen de la misma simulación)."""
import json
import zlib
from pathlib import Path

import numpy as np

from sports.nba import modelo as m

# Supuestos iniciales (no calibrados). config.json -> "picks" los reemplaza.
CFG = {"simulaciones": 10000, "min_partidos": 8, "minutos_min": 14, "peso_reciente": 0.93, "uso_por_baja": 0.5,
       "prob_faltas": 0.04, "margen_paliza": 18, "margen_momio": 0.05, "causa_min": 3.0, "error_posible": 0.20,
       "cal_casos": 200, "cal_dif": 0.03}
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


def factores_rival(hist):
    """Lo que permite cada equipo frente a la liga, contraído (20 partidos ficticios de liga)."""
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
    return {e: {k: (x[k] / liga[k] * len(juegos[e]) + 20) / (len(juegos[e]) + 20) if liga[k] else 1.0
                for k in liga} for e, x in por.items()}


def simular(filas, cfg, rng, margen=0.0, ventaja_min=None, uso=None, rival=None, limite=False):
    """Devuelve {estadística: arreglo} si el jugador juega. ventaja_min y uso pueden ser arreglos (dudosos)."""
    n = cfg["simulaciones"]
    ult = filas[-30:]
    w = cfg["peso_reciente"] ** np.arange(len(ult) - 1, -1, -1)
    col = lambda k: np.array([f[k] for f in ult], float)
    mins = col("min")
    media = float(w @ mins / w.sum())
    desv = max(2.5, float(np.sqrt(w @ (mins - media) ** 2 / w.sum())))
    esperado = media + (0 if ventaja_min is None else ventaja_min)
    mm = np.clip(rng.normal(esperado, desv, n), 1, 44)
    # escenarios: paliza, faltas y regreso con límite
    paliza = np.abs(rng.normal(margen, 13.5, n)) > cfg["margen_paliza"]
    mm = np.where(paliza, mm * (0.88 if media >= 24 else 1.12), mm)
    mm = np.where(rng.random(n) < cfg["prob_faltas"], mm * 0.7, mm)
    if limite:
        mm = np.where(rng.random(n) < 0.3, mm * 0.75, mm)
    suma = lambda k: float(w @ col(k))
    minutos = suma("min")
    tiros = (suma("fga") + 0.3 * 100) / (minutos + 100)
    libres = (suma("fta") + 0.09 * 100) / (minutos + 100)
    prop3 = (suma("tpa") + 0.38 * 20) / (suma("fga") + 20)
    p3 = (suma("tri") + 0.355 * 60) / (suma("tpa") + 60)
    p2 = (suma("fgm") - suma("tri") + 0.52 * 60) / (suma("fga") - suma("tpa") + 60)
    pl = (suma("ftm") + 0.77 * 25) / (suma("fta") + 25)
    forma = rng.gamma(25, 1 / 25, n)  # un mismo "buen o mal día" une las estadísticas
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
        sale[k] = rng.poisson(tasa * mm * forma * rng.gamma(12, 1 / 12, n) * rv.get(k, 1.0))
    return sale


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
            if 0.81 <= q <= 0.955:
                sale.append({"linea": float(L), "lado": "más", "p": q, "alterna": True})
                break
    return sale


def banda(p):
    return str(int(min(p, 0.999) * 10) * 10)


def calibrada(cal, mercado, p, cfg):
    c = (cal.get(mercado) or {}).get(banda(p))
    return bool(c and c["casos"] >= cfg["cal_casos"] and abs(c["predicho"] - c["real"]) < cfg["cal_dif"])


def calidad(n, mins, desv):
    if n < 12 or mins < 20:
        return "C", "muestra chica o pocos minutos"
    if n < 25 or desv > 6:
        return "B", "minutos variables" if desv > 6 else "muestra media"
    return "A", "muestra amplia y minutos estables"


def partido(proy, hist, rival_de, local, visita, bajas, margen, cfg=None, cal=None):
    """Picks de un partido. `proy` es el Proyector (plantillas e historial de minutos)."""
    cfg = dict(CFG, **(cfg or {}))
    if cal is None:
        cal = json.loads(CALIBRACION.read_text(encoding="utf-8")) if CALIBRACION.exists() else {}
    rng = np.random.default_rng(zlib.crc32(("%s%s%s" % (local, visita, proy.dia)).encode()))
    n = cfg["simulaciones"]
    jugadores, lista, fuera = [], [], []
    evaluados = 0
    for eq, rival, mg in ((local, visita, margen), (visita, local, -margen)):
        estados = {proy_clave(x["jugador"]): x["estado"].lower() for x in bajas.get(eq, [])}
        nombres = proy.plantillas.get(eq, {})
        activos = proy.activos(eq)
        prob = {j: m.PROB_JUGAR.get(estados.get(proy_clave(nombres[j]), ""), 1.0) for j in activos}
        juegos = sorted({(f["dia"], f["pid"]) for filas in hist.values() for f in filas if f["eq"] == eq})[-10:]
        ids = {g[1] for g in juegos}
        # Solo pesa la parte de la ausencia que las estadísticas recientes aún NO reflejan
        libres_min, libres_tiros, causas = np.zeros(n), np.zeros(n), []
        for j, p in prob.items():
            filas = [f for f in hist.get(j, []) if f["eq"] == eq and f["pid"] in ids]
            if p == 1 or not filas:
                continue
            juega = rng.random(n) < p
            frac = len(filas) / len(ids)
            mj = np.mean([f["min"] for f in filas])
            libres_min += np.where(juega, 0, mj * frac)
            libres_tiros += np.where(juega, 0, np.mean([f["fga"] for f in filas]) * frac)
            if mj >= 18:
                causas.append((j, nombres[j]))
        disp = {j: float(np.mean([f["min"] for f in hist[j][-10:]])) for j, p in prob.items()
                if p > 0 and hist.get(j)}
        pesos = {j: v * max(40 - v, 0) for j, v in disp.items()}
        tp = sum(pesos.values()) or 1
        for j, nombre in ((j, nombres[j]) for j in prob):
            evaluados += 1
            filas = hist.get(j, [])
            motivo = ("no juega (%s)" % estados.get(proy_clave(nombre), "out") if prob[j] == 0 else
                      "sin ningún partido con datos" if j not in disp else None)
            if motivo:
                fuera.append([nombre, motivo])
                continue
            extra = libres_min * pesos[j] / tp
            uso = 1 + cfg["uso_por_baja"] * np.clip(libres_tiros / 88, 0, 0.4)
            limite = prob[j] < 1 or (proy.dia - _fecha(filas[-1]["dia"])).days >= 12
            sim = simular(filas, cfg, rng, mg, extra, uso, rival_de.get(rival), limite)
            datos = mercados(sim)
            ganancia = float(extra.mean())
            causa = None
            if causas and ganancia >= cfg["causa_min"]:
                causa = "baja de %s: +%.0f min" % (", ".join(c[1] for c in causas[:2]), ganancia)
            fr = rival_de.get(rival, {})
            prelim = prob[j] < 1 or any(0 < prob[c[0]] < 1 for c in causas)
            q, razon = calidad(len(filas), disp[j], float(np.std([f["min"] for f in filas[-15:]])))
            if limite:
                q, razon = "C", "dudoso o regresa de ausencia"
            if filas[-1]["eq"] != eq:
                q, razon = "C", "cambió de equipo y aún no juega con este"
            if len(filas) < cfg["min_partidos"]:
                q, razon = "C", "solo %d partidos con datos" % len(filas)
            elif disp[j] < cfg["minutos_min"]:
                q, razon = "C", "juega pocos minutos"
            curvas = {}
            for k, x in datos.items():
                previos = [sum(f[c] for c in MERCADOS[k]) for f in filas]
                if np.median(previos[-10:]) < 1:
                    continue
                c = curva(x)
                if not c:
                    continue
                curvas[k] = c
                # causa medida: la baja (minutos) o el rival (lo que permite)
                por_rival = [(s, fr.get(s, 1.0)) for s in MERCADOS[k] if abs(fr.get(s, 1.0) - 1) >= 0.05]
                con_el = {g["pid"] for g in hist.get(causas[0][0], [])} if causas else set()
                sin = [sum(f[s] for s in MERCADOS[k]) for f in filas[-60:] if causas and f["pid"] not in con_el]
                motivo_k = causa
                if motivo_k and len(sin) >= 5:
                    motivo_k += "; sin él promedió %.1f en %d partidos" % (np.mean(sin), len(sin))
                if not motivo_k and por_rival:
                    motivo_k = "rival permite %+.0f%%" % (100 * (por_rival[0][1] - 1))
                for cd in candidatos(x, previos, cfg):
                    p = cd["p"]
                    mo = momio_minimo(p, cfg)
                    seccion = "alta" if 0.81 <= p <= 0.955 else "oportunidad" if mo > 1.30 else None
                    if not seccion or (seccion == "alta" and q == "C"):
                        continue
                    if seccion == "oportunidad" and (not motivo_k or p < 0.55 or (causa is None and (
                            cd["lado"] == "más") != (por_rival[0][1] > 1))):
                        continue
                    lista.append(dict(cd, p=round(p, 3), jugador=nombre, equipo=eq, mercado=k, momio_min=mo,
                                      seccion=seccion, calidad=q, razon=razon, causa=motivo_k, preliminar=prelim,
                                      calibrado=calibrada(cal, k, p, cfg)))
            if curvas:
                jugadores.append({"jugador": nombre, "equipo": eq, "min": round(float(sim["min"].mean()), 1),
                                  "tiros": round(float(sim["tiros"].mean()), 1), "calidad": q, "razon": razon,
                                  "preliminar": prelim, "curvas": curvas,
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
    return {"lista": visibles, "jugadores": jugadores,
            "embudo": {"evaluados": evaluados, "descartados": fuera, "candidatos": len(visibles)},
            "error_posible": cfg["error_posible"], "margen_momio": cfg["margen_momio"]}


def _fecha(texto):
    from datetime import date
    return date.fromisoformat(texto)


def proy_clave(nombre):
    from sports.nba.proyeccion import clave
    return clave(nombre)
