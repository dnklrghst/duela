"""NHL H2: examen del modelo contra las referencias. Lo abre Modelo_NHL.cmd.

  python -m sports.nhl.evaluar             examina con los ajustes guardados en parametros.json
  python -m sports.nhl.evaluar --ajustar   vuelve a elegir los ajustes (SOLO con 2017-2023) y los guarda
"""
import json
import math
import random
import sys
from datetime import date
from pathlib import Path

from core import util
from sports.nhl import historial, modelo as m

AJUSTE = range(2017, 2024)   # 2011-2016 solo sirven de arranque
EXAMEN = range(2024, 2027)
NUEVA = range(2027, 2028)    # partidos que no existían al fijar el plan
PARAMETROS = Path(__file__).with_name("parametros.json")

REJILLA = {"k": (0.01, 0.015, 0.02, 0.03, 0.045), "arrastre": (0.5, 0.65, 0.8, 0.9),
           "peso_goles": (0.15, 0.3, 0.45, 0.65, 1.0), "k_portero": (500, 1000, 2000, 4000),
           "coef_portero": (0.0, 0.5, 0.75, 1.0, 1.25)}
REJILLA_ELO = {"k": (3, 4, 6, 8, 11), "casa": (15, 30, 45), "arrastre": (0.5, 0.65, 0.8)}


def media(x):
    return sum(x) / len(x)


def de(partidos, temporadas):
    return [p for p in partidos if p["season"] in temporadas]


def gano(p):
    return 1 if p["marcador"][0] > p["marcador"][1] else 0


def perdida(prob, real):
    """Pérdida logarítmica: castiga estar muy seguro y fallar. Menos es mejor."""
    prob = max(1e-9, min(1 - 1e-9, prob))
    return -math.log(prob if real else 1 - prob)


def logistica_ajustada(xs, ys, vueltas=25):
    """(c0, c1) de la mejor curva prob = logistica(c0 + c1*x)."""
    c0 = c1 = 0.0
    for _ in range(vueltas):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y in zip(xs, ys):
            p = m.logistica(c0 + c1 * x)
            w = p * (1 - p)
            g0, g1 = g0 + y - p, g1 + (y - p) * x
            h00, h01, h11 = h00 + w, h01 + w * x, h11 + w * x * x
        det = h00 * h11 - h01 * h01
        if det <= 1e-12:
            break
        c0, c1 = c0 + (h11 * g0 - h01 * g1) / det, c1 + (h00 * g1 - h01 * g0) / det
    return c0, c1


def pendiente(pares):
    abajo = sum(x * x for x, _ in pares)
    return sum(x * y for x, y in pares) / abajo if abajo else 0.0


def error_base(partidos, conf):
    """Lo que se minimiza al ajustar: error cuadrático de los goles sin portería vacía."""
    pron = m.recorrer(partidos, conf)[0]
    return media([(p["reg"][i] - p["vacia"][i] - pron[p["id"]]["base"][i]) ** 2
                  for p in de(partidos, AJUSTE) for i in (0, 1)])


def ajustar(partidos, hablar):
    """Elige todo mirando únicamente hasta la última temporada de AJUSTE."""
    vistos = [p for p in partidos if p["season"] <= AJUSTE[-1]]
    conf = {"k": 0.02, "arrastre": 0.65, "peso_goles": 0.45, "k_portero": 1000, "coef_portero": 0.75}
    hablar("Ajustando el modelo (tarda unos minutos)...")
    mejor = error_base(vistos, conf)
    for vuelta in range(4):
        cambio = False
        for nombre, valores in REJILLA.items():
            for v in valores:
                if v == conf[nombre]:
                    continue
                err = error_base(vistos, dict(conf, **{nombre: v}))
                if err < mejor - 1e-7:
                    mejor, conf[nombre], cambio = err, v, True
        hablar("   vuelta %d: error %.4f" % (vuelta + 1, mejor))
        if not cambio:
            break
    base = de(vistos, AJUSTE)

    # Partidos seguidos: lo que sobra o falta en esos casos
    pron, _ = m.recorrer(vistos, conf)
    estado_dias = {}
    ataque, defensa, resto = [], [], []
    for grupo in m.por_fecha(vistos):
        ayer = {p["id"]: [estado_dias.get(e) == (date.fromisoformat(p["fecha"]).toordinal() - 1)
                          for e in (p["local"], p["visita"])] for p in grupo}
        for p in grupo:
            for e in (p["local"], p["visita"]):
                estado_dias[e] = date.fromisoformat(p["fecha"]).toordinal()
            if p["season"] not in AJUSTE:
                continue
            for i in (0, 1):
                sobra = p["reg"][i] - p["vacia"][i] - pron[p["id"]]["base"][i]
                if ayer[p["id"]][i]:
                    ataque.append(sobra)
                if ayer[p["id"]][1 - i]:
                    defensa.append(sobra)
                if not ayer[p["id"]][i] and not ayer[p["id"]][1 - i]:
                    resto.append(sobra)
    conf["seguido_ataque"] = round(media(ataque) - media(resto), 4)
    conf["seguido_defensa"] = round(media(defensa) - media(resto), 4)

    pron, _ = m.recorrer(vistos, conf)
    dif = {p["id"]: pron[p["id"]]["base"][0] - pron[p["id"]]["base"][1] for p in base}
    liga_vacia = {p["id"]: media(pron[p["id"]]["vacia"]) for p in base}  # con vacia_dif = 0 es la de la liga
    conf["vacia_dif"] = round(pendiente([(s * dif[p["id"]], p["vacia"][i] - liga_vacia[p["id"]])
                                         for p in base for i, s in ((0, 1), (1, -1))]), 4)
    prorrogas = [p for p in base if p["final"] == "OT"]
    conf["prorroga_dif"] = round(logistica_ajustada([dif[p["id"]] for p in prorrogas],
                                                    [gano(p) for p in prorrogas])[1], 4)
    reales = [gano(p) for p in base]
    c0, c1 = logistica_ajustada([dif[p["id"]] for p in base], reales)
    conf["gana_c0"], conf["gana_c1"] = round(c0, 4), round(c1, 4)

    hablar("Ajustando las referencias (Elo y curvas de ganador)...")
    combos = [{"k": k, "casa": c, "arrastre": a} for k in REJILLA_ELO["k"] for c in REJILLA_ELO["casa"]
              for a in REJILLA_ELO["arrastre"]]

    def evaluar_elo(c):
        e = m.elo(vistos, c)
        curva = logistica_ajustada([e[p["id"]] for p in base], reales, 8)
        return media([perdida(m.logistica(curva[0] + curva[1] * e[p["id"]]), y) for p, y in zip(base, reales)]), curva

    mejor_elo = min(combos, key=lambda c: evaluar_elo(c)[0])
    ref = m.referencias(vistos)
    curva_equipo = logistica_ajustada([ref[p["id"]]["equipo"]["final"][0] - ref[p["id"]]["equipo"]["final"][1]
                                       for p in base], reales)
    e = m.elo(vistos, mejor_elo)
    par = {"modelo": conf, "elo": mejor_elo, "curva_elo": [round(x, 4) for x in evaluar_elo(mejor_elo)[1]],
           "curva_equipo": [round(x, 4) for x in curva_equipo],
           "elo_margen": round(pendiente([(e[p["id"]], p["marcador"][0] - p["marcador"][1]) for p in base]), 4)}
    return par


def intervalo(partidos, diferencias, veces=2000):
    """IC 90% de la mejora, remuestreando semanas completas."""
    bloques = {}
    for p, d in zip(partidos, diferencias):
        bloques.setdefault(date.fromisoformat(p["fecha"]).isocalendar()[:2], []).append(d)
    bloques = [(sum(b), len(b)) for b in bloques.values()]
    azar = random.Random(7)
    medias = []
    for _ in range(veces):
        muestra = azar.choices(bloques, k=len(bloques))
        medias.append(sum(s for s, _ in muestra) / sum(n for _, n in muestra))
    medias.sort()
    return medias[int(veces * 0.05)], medias[int(veces * 0.95) - 1]


def tabla(partidos, columnas, contra):
    """columnas: {nombre: [error cuadrático o pérdida de cada partido]}. Mejora de `contra` sobre cada una."""
    salida = {}
    for nombre, err in columnas.items():
        salida[nombre] = {"error": media(err)}
        if nombre != contra:
            difs = [b - a for a, b in zip(columnas[contra], err)]
            salida[nombre].update(mejora=media(difs), ic90=intervalo(partidos, difs))
    return salida


MEDIDAS = (("equipo", "GOLES DE CADA EQUIPO en 60 minutos", "reg"), ("total", "TOTAL DE GOLES (marcador final)", "final"),
           ("margen", "DIFERENCIA DE GOLES (marcador final)", "final"))


def errores(p, par_goles, clave):
    real = p["reg"] if clave == "equipo" else p["marcador"]
    if clave == "equipo":
        return ((real[0] - par_goles[0]) ** 2 + (real[1] - par_goles[1]) ** 2) / 2
    signo = 1 if clave == "total" else -1
    return (real[0] + signo * real[1] - par_goles[0] - signo * par_goles[1]) ** 2


def examinar(partidos, par, temporadas):
    conf = par["modelo"]
    pron = m.recorrer(partidos, conf)[0]
    sin_portero = m.recorrer(partidos, conf, con_portero=False)[0]
    ref = m.referencias(partidos)
    e = m.elo(partidos, par["elo"])
    g = de(partidos, temporadas)
    res = {"partidos": len(g)}
    for clave, _, marca in MEDIDAS:
        columnas = {
            "Promedio de liga": [errores(p, ref[p["id"]]["liga"][marca], clave) for p in g],
            "Promedio del equipo": [errores(p, ref[p["id"]]["equipo"][marca], clave) for p in g],
            "Modelo sin portero": [errores(p, sin_portero[p["id"]][marca], clave) for p in g],
            "Modelo": [errores(p, pron[p["id"]][marca], clave) for p in g],
        }
        if clave == "margen":
            columnas["Elo"] = [(p["marcador"][0] - p["marcador"][1] - par["elo_margen"] * e[p["id"]]) ** 2 for p in g]
        res[clave] = tabla(g, columnas, "Modelo")
    c0, c1 = par["curva_elo"]
    q0, q1 = par["curva_equipo"]
    probs = {
        "Promedio de liga": [ref[p["id"]]["liga"]["gana_local"] for p in g],
        "Promedio del equipo": [m.logistica(q0 + q1 * (ref[p["id"]]["equipo"]["final"][0]
                                                       - ref[p["id"]]["equipo"]["final"][1])) for p in g],
        "Elo": [m.logistica(c0 + c1 * e[p["id"]]) for p in g],
        "Modelo sin portero": [sin_portero[p["id"]]["gana_local"] for p in g],
        "Modelo": [pron[p["id"]]["gana_local"] for p in g],
    }
    res["ganador"] = tabla(g, {n: [perdida(x, gano(p)) for p, x in zip(g, v)] for n, v in probs.items()}, "Modelo")
    for n, v in probs.items():
        res["ganador"][n]["acierto"] = 100 * media([(x > 0.5) == bool(gano(p)) for p, x in zip(g, v)])
    res["control"] = {  # dicho contra pasado, en las partes que se manejan aparte
        "Goles a portería vacía por partido": (media([sum(pron[p["id"]]["vacia"]) for p in g]),
                                               media([sum(p["vacia"]) for p in g])),
        "Partidos a prórroga o penales (%)": (100 * media([pron[p["id"]]["empate"] for p in g]),
                                              100 * media([p["final"] != "REG" for p in g])),
        "Goles totales por partido": (media([sum(pron[p["id"]]["final"]) for p in g]),
                                      media([sum(p["marcador"]) for p in g])),
        "Gana el local (%)": (100 * media([pron[p["id"]]["gana_local"] for p in g]), 100 * media(list(map(gano, g)))),
    }
    return res


REFERENCIAS = ("Promedio de liga", "Promedio del equipo", "Elo")


def decidir(res):
    """Regla fijada antes de mirar el examen: el modelo se usa en una medida solo si TODO el intervalo de su mejora
    sobre CADA referencia es positivo. Si no, se usa la referencia con menor error."""
    salida = {}
    for clave in ("equipo", "total", "margen", "ganador"):
        refs = {n: f for n, f in res[clave].items() if n in REFERENCIAS}
        if all(f["ic90"][0] > 0 for f in refs.values()):
            salida[clave] = "Modelo"
        else:
            salida[clave] = min(refs, key=lambda n: refs[n]["error"])
    return salida


def informe(res, titulo, con_decision=True):
    lineas = ["%s: %d partidos." % (titulo, res["partidos"]),
              "Error: menos es mejor. Mejora = cuánto gana el Modelo a esa fila (positivo = gana el Modelo).", ""]
    for clave, nombre in [(c, t) for c, t, _ in MEDIDAS] + [("ganador", "GANADOR (probabilidad)")]:
        lineas.append(nombre)
        for n, f in res[clave].items():
            t = "  %-20s error %7.4f" % (n, f["error"])
            if "acierto" in f:
                t += "  acierto %4.1f%%" % f["acierto"]
            if "mejora" in f:
                t += "  mejora %+.4f (entre %+.4f y %+.4f)" % (f["mejora"], *f["ic90"])
            lineas.append(t)
        lineas.append("")
    lineas.append("Control (dicho / pasó)")
    lineas += ["  %-36s %6.2f / %6.2f" % (n, a, b) for n, (a, b) in res["control"].items()]
    if con_decision:
        lineas += ["", "Qué se usa: " + "; ".join("%s: %s" % x for x in decidir(res).items())]
    return "\n".join(lineas)


def faltantes(db):
    """Temporadas que no están cargadas con los goles a portería vacía."""
    completas = {a for a, in db.execute("SELECT season FROM cargas WHERE completa=?", (historial.VERSION,))}
    faltan = [a for a in range(historial.PRIMERA, EXAMEN[-1] + 1) if a not in completas]
    vacias = {a for a, in db.execute("SELECT DISTINCT season FROM vacias")}
    jugadas = {a for a, in db.execute("SELECT DISTINCT season FROM periodos")}
    return sorted(set(faltan) | (jugadas - vacias))


def principal(argv, raiz=util.RAIZ, hablar=util.hablar):
    db = historial.abrir(raiz)
    try:
        if faltantes(db):
            hablar("Falta historial o está a medias. Corre primero Cargar_NHL.cmd.")
            return 1
        partidos = m.cargar_partidos(db)
    finally:
        db.close()
    if "--ajustar" in argv:
        par = ajustar(partidos, hablar)
        res = examinar(partidos, par, EXAMEN)
        par["usar"] = decidir(res)
        PARAMETROS.write_text(json.dumps(par, indent=1) + "\n", encoding="utf-8")
        hablar("Ajustes guardados en " + PARAMETROS.name)
    else:
        par = json.loads(PARAMETROS.read_text(encoding="utf-8"))
        hablar("Examinando (tarda unos segundos)...")
        res = examinar(partidos, par, EXAMEN)
    hablar(informe(res, "Examen 2023-24 a 2025-26"))
    if de(partidos, NUEVA):
        hablar("\n" + informe(examinar(partidos, par, NUEVA), "Prueba con partidos nuevos 2026-27", False))
    hablar("\nEl examen usa al portero que sí inició; antes del partido no siempre se sabe (mira 'Modelo sin portero')."
           "\nNo hay líneas históricas: nada de esto demuestra ventaja contra el mercado. Todo es práctica.")
    return 0


if __name__ == "__main__":
    util.hablar("== NHL: modelo de partido contra referencias ==")
    sys.exit(principal(sys.argv[1:]))
