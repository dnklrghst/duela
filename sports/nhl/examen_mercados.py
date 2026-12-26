"""NHL H3: calibración de cada mercado ("dijo X% / pasó Y%"). Lo abre Modelo_NHL.cmd.

  python -m sports.nhl.examen_mercados             examina con parametros_mercados.json
  python -m sports.nhl.examen_mercados --ajustar   vuelve a elegir las correcciones (SOLO 2017-2023) y los guarda
"""
import json
import math
import sys
from pathlib import Path

from core import util
from sports.nhl import evaluar as ev, historial, mercados as me, modelo as m

PARAMETROS = Path(__file__).with_name("parametros_mercados.json")
LIGA_N = 1500
BANDA_MIN = 200       # casos para opinar de una banda
DIF_BANDA = 0.05      # "sin calibrar" si una banda se desvía más que esto
DIF_TOTAL = 0.03      # ... o el promedio de todo el mercado más que esto


def ajustar_factores(lista, n, casillas, vueltas=5):
    """lista: (media local, media visita, goles local, goles visita). Un factor por diferencia de goles;
    el último vale para esa diferencia o más y queda fijo en 1."""
    factores = [1.0] * casillas
    real = [0] * casillas
    for _, _, x, y in lista:
        real[min(abs(x - y), casillas - 1)] += 1
    for _ in range(vueltas):
        dicho = [0.0] * casillas
        for a, b, _, _ in lista:
            t = me.con_medias(a, b, factores, n)
            for i in range(n):
                for j in range(n):
                    dicho[min(abs(i - j), casillas - 1)] += t[i][j]
        factores = [f * r / d for f, r, d in zip(factores, real, dicho)]
        factores = [f / factores[-1] for f in factores]
    return [round(f, 4) for f in factores]


def ajustar(partidos, par, hablar):
    vistos = [p for p in partidos if p["season"] <= ev.AJUSTE[-1]]
    ent = me.entradas(vistos, par)
    base = ev.de(vistos, ev.AJUSTE)
    hablar("Ajustando la tabla de marcadores (tarda unos minutos)...")
    lista = []
    for p in base:
        e = ent[p["id"]]
        regular = e["total"] - 0.22
        lista.append(((regular + e["dif"]) / 2, (regular - e["dif"]) / 2, p["reg"][0], p["reg"][1]))
    factores = {"partido": ajustar_factores(lista, me.GOLES, 5), "periodos": []}
    for k in range(3):
        hablar("   periodo %d..." % (k + 1))
        datos = [(a * ent[p["id"]]["reparto"][0][k], b * ent[p["id"]]["reparto"][1][k]) + p["periodos"][k + 1]
                 for p, (a, b, _, _) in zip(base, lista)]
        factores["periodos"].append(ajustar_factores(datos, me.GOLES_PERIODO, 4))
    return {"factores": factores}


def frecuencias(partidos):
    """Referencia simple: qué tan seguido salió cada opción en los últimos partidos de la liga (solo lo anterior).
    Devuelve ({game_id: {mercado: probs}}, frecuencias al final)."""
    ventanas, salida = {}, {}
    opciones = {n: 3 if n.endswith("tres_vias") else 2 for n in me.pasado(partidos[0])}

    def actual():
        fuera = {}
        for nombre, k in opciones.items():
            v = ventanas.setdefault(nombre, [m.Ventana(1 / k, LIGA_N) for _ in range(k)])
            fuera[nombre] = tuple(x.media() for x in v)
        return fuera

    for grupo in m.por_fecha(partidos):
        ahora = actual()
        for p in grupo:
            salida[p["id"]] = ahora
        for p in grupo:
            for nombre, cual in me.pasado(p).items():
                for i, v in enumerate(ventanas[nombre]):
                    v.sumar(1 if i == cual else 0)
    return salida, actual()


def bandas(pares):
    """[(límite, dicho, pasó, casos)] en tramos de 10 puntos."""
    grupos = {}
    for prob, salio in pares:
        grupos.setdefault(min(int(prob * 10), 9), []).append((prob, salio))
    return [(k * 10, ev.media([a for a, _ in g]), ev.media([b for _, b in g]), len(g))
            for k, g in sorted(grupos.items())]


def comprobar(partidos, par, ent, factores, g):
    """¿La tabla corregida describe los marcadores mejor que Poisson solo, y conserva lo ganado en H2?"""
    ref = m.referencias(partidos)
    solo = {"partido": [1.0]}
    dicho = {k: [0.0] * 5 for k in ("Poisson solo", "Corregida")}
    exacto = {k: [] for k in dicho}
    goles, margen = [], []
    for p in g:
        e = ent[p["id"]]
        d = me.partido(e, factores)
        local, visita = me.esperados(d["reg"])
        for nombre, t in (("Corregida", d["reg"]),
                          ("Poisson solo", me.matriz(local, visita, solo["partido"], me.GOLES))):
            exacto[nombre].append(-math.log(max(t[min(p["reg"][0], 12)][min(p["reg"][1], 12)], 1e-12)))
            for i, fila in enumerate(t):
                for j, x in enumerate(fila):
                    dicho[nombre][min(abs(i - j), 4)] += x / len(g)
        goles.append((local, visita))
        x, y = me.esperados(d["final"])
        margen.append(x - y)
    real = [ev.media([int(min(abs(p["reg"][0] - p["reg"][1]), 4) == k) for p in g]) for k in range(5)]
    mejora = {}
    for marca in ("liga", "equipo"):
        nuestros = [ev.errores(p, x, "equipo") for p, x in zip(g, goles)]
        suyos = [ev.errores(p, ref[p["id"]][marca]["reg"], "equipo") for p in g]
        mejora["goles por equipo vs " + marca] = ev.intervalo(g, [b - a for a, b in zip(nuestros, suyos)])
        nuestros = [(p["marcador"][0] - p["marcador"][1] - x) ** 2 for p, x in zip(g, margen)]
        suyos = [(p["marcador"][0] - p["marcador"][1] - ref[p["id"]][marca]["final"][0]
                  + ref[p["id"]][marca]["final"][1]) ** 2 for p in g]
        mejora["diferencia vs " + marca] = ev.intervalo(g, [b - a for a, b in zip(nuestros, suyos)])
    elo = m.elo(partidos, par["elo"])
    mejora["diferencia vs Elo"] = ev.intervalo(g, [
        (p["marcador"][0] - p["marcador"][1] - par["elo_margen"] * elo[p["id"]]) ** 2
        - (p["marcador"][0] - p["marcador"][1] - x) ** 2 for p, x in zip(g, margen)])
    return {"real": real, "dicho": dicho, "exacto": {k: ev.media(v) for k, v in exacto.items()}, "mejora": mejora}


def informe_control(c):
    lineas = ["Diferencia de goles a los 60 minutos (%)   0 (empate)      1      2      3     4+",
              "  %-38s" % "Pasó" + "".join("%7.1f" % (100 * x) for x in c["real"])]
    lineas += ["  %-38s" % n + "".join("%7.1f" % (100 * x) for x in v) for n, v in c["dicho"].items()]
    lineas.append("Error en el marcador exacto (menos es mejor): " +
                  ", ".join("%s %.4f" % x for x in c["exacto"].items()))
    lineas.append("Mejora que se conserva de H2 (intervalo del 90%; positivo = sigue ganando):")
    lineas += ["  %-32s entre %+.4f y %+.4f" % ((n,) + tuple(v)) for n, v in c["mejora"].items()]
    return "\n".join(lineas)


def examinar(partidos, par, ajustes, temporadas):
    ent = me.entradas(partidos, par)
    liga = frecuencias(partidos)[0]
    g = ev.de(partidos, temporadas)
    modelo = [me.probabilidades(me.partido(ent[p["id"]], ajustes["factores"])) for p in g]
    real = [me.pasado(p) for p in g]
    res = {"partidos": len(g), "mercados": {}}
    for nombre in real[0]:
        perdida = lambda probs, k: -math.log(max(probs[k], 1e-9))
        a = [perdida(x[nombre], r[nombre]) for x, r in zip(modelo, real)]
        b = [perdida(liga[p["id"]][nombre], r[nombre]) for p, r in zip(g, real)]
        # con dos opciones la calibración mira el "sí"; con tres, cada opción
        k = len(modelo[0][nombre])
        pares = [(x[nombre][i], int(r[nombre] == i)) for x, r in zip(modelo, real)
                 for i in (range(3) if k == 3 else (0,))]
        tramos = bandas(pares)
        desvio = max(abs(ev.media([x[nombre][i] for x in modelo]) - ev.media([int(r[nombre] == i) for r in real]))
                     for i in range(k))
        mal = desvio > DIF_TOTAL or any(n >= BANDA_MIN and abs(d - s) > DIF_BANDA for _, d, s, n in tramos)
        res["mercados"][nombre] = {
            "modelo": ev.media(a), "liga": ev.media(b), "ic90": ev.intervalo(g, [y - x for x, y in zip(a, b)]),
            "dicho": ev.media([x[nombre][0] for x in modelo]), "paso": ev.media([int(r[nombre] == 0) for r in real]),
            "bandas": tramos, "calibrado": not mal}
    return res


def decidir(res):
    """Regla fijada antes de mirar el examen: un mercado se activa solo si TODO el intervalo de su mejora sobre la
    frecuencia de la liga es positivo Y además está calibrado."""
    return {n: "Modelo" if f["ic90"][0] > 0 and f["calibrado"] else "Liga" for n, f in res["mercados"].items()}


def informe(res, titulo, usar=None):
    lineas = ["%s: %d partidos. Dijo/pasó = primera opción (local, o 'sí/más de')." % (titulo, res["partidos"]),
              "%-20s %13s %15s  %s" % ("Mercado", "dijo / pasó", "error mod/liga", "por tramos: dijo>pasó (200+ casos)")]
    for n, f in res["mercados"].items():
        tramos = " ".join("%.0f>%.0f" % (100 * d, 100 * s) for _, d, s, c in f["bandas"] if c >= BANDA_MIN)
        estado = "" if usar is None else " ACTIVO" if usar[n] == "Modelo" else " no"
        lineas.append("%-20s %5.1f / %5.1f  %.4f/%.4f  %s%s%s" % (
            n, 100 * f["dicho"], 100 * f["paso"], f["modelo"], f["liga"], tramos,
            "" if f["calibrado"] else " (sin calibrar)", estado))
    return "\n".join(lineas)


def principal(argv, raiz=util.RAIZ, hablar=util.hablar):
    db = historial.abrir(raiz)
    try:
        if ev.faltantes(db):
            hablar("Falta historial o está a medias. Corre primero Cargar_NHL.cmd.")
            return 1
        partidos = [p for p in m.cargar_partidos(db) if len(p["periodos"]) == 3]
    finally:
        db.close()
    par = json.loads(ev.PARAMETROS.read_text(encoding="utf-8"))
    if "--ajustar" in argv:
        ajustes = ajustar(partidos, par, hablar)
        res = examinar(partidos, par, ajustes, ev.EXAMEN)
        ajustes["usar"] = decidir(res)
        ajustes["liga"] = {n: [round(x, 4) for x in v] for n, v in frecuencias(
            [p for p in partidos if p["season"] <= ev.EXAMEN[-1]])[1].items()}
        PARAMETROS.write_text(json.dumps(ajustes, indent=1) + "\n", encoding="utf-8")
        hablar("Ajustes guardados en " + PARAMETROS.name)
    else:
        ajustes = json.loads(PARAMETROS.read_text(encoding="utf-8"))
        hablar("Examinando (puede tardar un minuto)...")
        res = examinar(partidos, par, ajustes, ev.EXAMEN)
    hablar(informe_control(comprobar(partidos, par, me.entradas(partidos, par), ajustes["factores"],
                                     ev.de(partidos, ev.EXAMEN))) + "\n")
    hablar(informe(res, "Examen 2023-24 a 2025-26", ajustes["usar"]))
    if ev.de(partidos, ev.NUEVA):
        hablar("\n" + informe(examinar(partidos, par, ajustes, ev.NUEVA), "Partidos nuevos 2026-27"))
    hablar("\nSin líneas históricas: nada de esto demuestra ventaja contra el mercado. Todo es práctica.")
    return 0


if __name__ == "__main__":
    util.hablar("== NHL: mercados de partido y periodos ==")
    sys.exit(principal(sys.argv[1:]))
