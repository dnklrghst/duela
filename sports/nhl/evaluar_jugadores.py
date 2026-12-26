"""NHL H5: examen de las proyecciones de jugador. Lo abre Modelo_NHL.cmd.

  python -m sports.nhl.evaluar_jugadores             examina con parametros_jugadores.json
  python -m sports.nhl.evaluar_jugadores --ajustar   vuelve a elegir los ajustes (SOLO 2017-2023) y los guarda

Se compara contra dos referencias simples: el promedio de los últimos 10 partidos del jugador y el de los
últimos 82. Una estadística se activa solo si le gana a LAS DOS con todo el intervalo del 90% (2024-2026).
La prueba supone que se sabe quién juega (y qué portero abre).
"""
import json
import random
import sys
from pathlib import Path

from core import util
from sports.nhl import evaluar as ev, historial, proyecciones as pr

PARAMETROS = Path(__file__).with_name("parametros_jugadores.json")
REALES = {"tiros": lambda x: x[pr.TIROS], "goles": lambda x: x[pr.G], "asistencias": lambda x: x[pr.A],
          "puntos": lambda x: x[pr.G] + x[pr.A], "bloqueos": lambda x: x[pr.BLOQ], "hits": lambda x: x[pr.HITS]}
ALFAS = (0.08, 0.12, 0.18, 0.25, 0.35)
DECAE = (0.97, 0.98, 0.99, 0.995)
FRENOS = (1000, 2500, 5000, 10000, 20000)   # segundos de "jugador promedio" que se mezclan
PESOS = {"rival": (0.0, 0.25, 0.5, 0.75, 1.0), "casa": (0.0, 0.5, 1.0), "arena": (0.0, 0.5, 0.75, 1.0),
         "por_tiro": (0.0, 0.25, 0.5, 0.75, 1.0), "punteria": (50, 100, 200, 400), "pp": (0.0, 0.5, 1.0)}
USA = {"tiros": ("rival", "casa"), "asistencias": ("rival", "casa"), "bloqueos": ("rival", "casa", "arena"),
       "hits": ("rival", "casa", "arena"), "goles": ("por_tiro", "punteria", "rival", "casa", "pp")}
REJILLA_PORTERO = {"peso_rival": (0.3, 0.4, 0.5, 0.6, 0.7), "encoge": (0.4, 0.6, 0.8, 1.0),
                   "freno": (500, 1000, 2000, 4000, 8000), "casa": (0.0, 0.5, 1.0)}


def recorrer(dias, estado, temporadas, fila_jugador, fila_portero, alfa):
    """Camina fecha por fecha: primero proyecta (con lo anterior), después aprende."""
    ultima = max(temporadas)
    for fecha, season, patinadores, porteros in dias:
        if season > ultima:
            break
        if season in temporadas:
            for f in patinadores:
                j = estado.jugadores.get(f[1])
                if j is not None and j.n >= pr.MIN_PREVIOS:
                    fila_jugador(estado, fecha, j, f, alfa)
            for f in porteros:
                p = estado.porteros.get(f[1])
                if f[6] and p is not None and len(p["rec"]) >= pr.MIN_PREVIOS:
                    fila_portero(estado, fecha, p, f)
        estado.aprender(season, patinadores, porteros)


def mse(predichos, reales):
    return sum((a - b) * (a - b) for a, b in zip(predichos, reales)) / len(reales)


def elegir_alfa(dias, hablar):
    estado, errores = pr.Estado(0.98, ALFAS), {a: [0.0, 0] for a in ALFAS}

    def fila(estado, fecha, j, f, alfa):
        for a in ALFAS:
            errores[a][0] += (j.toi[a] - f[7]) ** 2
            errores[a][1] += 1

    recorrer(dias, estado, set(ev.AJUSTE), fila, lambda *a: None, None)
    alfa = min(ALFAS, key=lambda a: errores[a][0] / errores[a][1])
    hablar("Minutos: se usa memoria %s." % alfa)
    return alfa


def recoger(dias, decae, alfa, temporadas):
    """(componentes, filas reales) de patinadores y porteros."""
    comps, reales, porteros, atajadas = [], [], [], []

    def jugador(estado, fecha, j, f, a):
        comps.append(estado.componentes(j, f[4], f[5], f[9], a))
        reales.append(f[8])

    def portero(estado, fecha, p, f):
        porteros.append(estado.portero(f[1], f[3], f[4], f[5]))
        atajadas.append(f[8])

    recorrer(dias, pr.Estado(decae, (alfa,)), temporadas, jugador, portero, alfa)
    return comps, reales, porteros, atajadas


def mejor_de(k, comps, y, p):
    """Busca uno por uno el mejor valor de cada peso."""
    error = lambda q: mse([pr.estadistica(k, c, q) for c in comps], y)
    mejor = error(p)
    for nombre in ("freno",) + USA[k]:
        for v in (FRENOS if nombre == "freno" else PESOS[nombre]):
            if v != p[nombre]:
                e = error(dict(p, **{nombre: v}))
                if e < mejor:
                    mejor, p = e, dict(p, **{nombre: v})
    return mejor, p


def ajustar(dias, hablar):
    alfa = elegir_alfa(dias, hablar)
    mejores = {}
    for decae in DECAE:
        hablar("Probando memoria %s (tarda unos minutos)..." % decae)
        comps, reales, porteros, atajadas = recoger(dias, decae, alfa, set(ev.AJUSTE))
        # para elegir basta uno de cada dos casos
        comps, reales = comps[::2], reales[::2]
        for k in USA:
            inicial = {"freno": 5000, "rival": 0.5, "casa": 0.5}
            if "arena" in USA[k]:
                inicial["arena"] = 0.5
            if k == "goles":
                inicial.update(por_tiro=0.5, punteria=100, pp=0.0)
            e, p = mejor_de(k, comps, [REALES[k](x) for x in reales], inicial)
            if k not in mejores or e < mejores[k][0]:
                mejores[k] = (e, p, decae)
        del comps, reales
    # una sola memoria para todo (la que menos estorba en conjunto)
    decae = max(DECAE, key=lambda d: sum(v[2] == d for v in mejores.values()))
    comps, reales, porteros, atajadas = recoger(dias, decae, alfa, set(ev.AJUSTE))
    comps, reales = comps[::2], reales[::2]
    stats = {k: mejor_de(k, comps, [REALES[k](x) for x in reales], mejores[k][1])[1] for k in USA}
    p = {"peso_rival": 0.5, "encoge": 0.8, "freno": 2000, "casa": 0.5}
    for _ in range(2):
        for nombre, valores in REJILLA_PORTERO.items():
            p[nombre] = min(valores, key=lambda v: mse([pr.atajadas(c, dict(p, **{nombre: v})) for c in porteros],
                                                        atajadas))
    # al abridor a veces lo sacan: qué parte de lo esperado termina atajando
    p["parte"] = round(sum(atajadas) / sum(pr.atajadas(c, p) for c in porteros), 4)
    return {"decae": decae, "alfa_toi": alfa, "stats": stats, "atajadas": p}


def intervalo(fechas, mejoras, veces=1000):
    """Intervalo del 90% de la mejora media, remuestreando fechas completas."""
    grupos = {}
    for f, x in zip(fechas, mejoras):
        g = grupos.setdefault(f, [0.0, 0])
        g[0] += x
        g[1] += 1
    lista = list(grupos.values())
    azar = random.Random(7)
    medias = sorted(sum(g[0] for g in m) / sum(g[1] for g in m)
                    for m in (azar.choices(lista, k=len(lista)) for _ in range(veces)))
    return [medias[int(veces * 0.05)], medias[int(veces * 0.95)]]


def resumen(fechas, modelo, reciente, largo, real):
    err = lambda x: [(a - b) * (a - b) for a, b in zip(x, real)]
    m, r, l = err(modelo), err(reciente), err(largo)
    n = len(real)
    return {"casos": n, "error": sum(m) / n, "reciente": sum(r) / n, "largo": sum(l) / n,
            "dicho": sum(modelo) / n, "paso": sum(real) / n,
            "ic_reciente": intervalo(fechas, [b - a for a, b in zip(m, r)]),
            "ic_largo": intervalo(fechas, [b - a for a, b in zip(m, l)])}


def gana(f):
    return f["ic_reciente"][0] > 0 and f["ic_largo"][0] > 0


def examinar(dias, par, temporadas):
    """{estadística: resumen} en esas temporadas."""
    nombres = ("minutos",) + pr.STATS + ("atajadas",)
    datos = {k: ([], [], [], [], []) for k in nombres}  # fechas, modelo, reciente, largo, real

    def anotar(k, *valores):
        for lista, v in zip(datos[k], valores):
            lista.append(v)

    def jugador(estado, fecha, j, f, alfa):
        comp = estado.componentes(j, f[4], f[5], f[9], alfa)
        x = pr.patinador(comp, par["stats"])
        cols = [[sum(v) / len(cola) for v in zip(*cola)] for cola in (j.rec, j.largo)]
        for k in pr.STATS:
            anotar(k, fecha, x[k], REALES[k](cols[0]), REALES[k](cols[1]), REALES[k](f[8]))
        anotar("minutos", fecha, x["minutos"], cols[0][-1] / 60, cols[1][-1] / 60, f[7] / 60)

    def portero(estado, fecha, p, f):
        x = pr.atajadas(estado.portero(f[1], f[3], f[4], f[5]), par["atajadas"])
        anotar("atajadas", fecha, x, sum(p["rec"]) / len(p["rec"]), sum(p["largo"]) / len(p["largo"]), f[8])

    recorrer(dias, pr.Estado(par["decae"], (par["alfa_toi"],)), set(temporadas), jugador, portero, par["alfa_toi"])
    return {k: resumen(*v) for k, v in datos.items() if v[4]}


def informe(res, titulo, usar=None):
    lineas = [titulo, "%-12s %8s %8s %8s %8s %13s %s" % ("", "casos", "Duela", "últ. 10", "últ. 82",
                                                         "dicho/pasó", "intervalo vs 10 | vs 82")]
    for k, f in res.items():
        estado = "" if usar is None else "  ACTIVO" if usar[k] else "  no"
        lineas.append("%-12s %8d %8.4f %8.4f %8.4f %6.3f/%6.3f %+.4f %+.4f | %+.4f %+.4f%s" % (
            (k, f["casos"], f["error"], f["reciente"], f["largo"], f["dicho"], f["paso"])
            + tuple(f["ic_reciente"]) + tuple(f["ic_largo"]) + (estado,)))
    return "\n".join(lineas)


EXTRAS = (("hits", "arena"), ("bloqueos", "arena"), ("goles", "pp"))


def control(dias, par, temporadas):
    """¿Aporta corregir por la arena (hits, bloqueos) o separar el power play (goles)?
    {(estadística, extra): (mejora media del error al usarlo completo, intervalo del 90%)}"""
    casos, fechas = [], []

    def jugador(estado, fecha, j, f, alfa):
        casos.append((estado.componentes(j, f[4], f[5], f[9], alfa), f[8]))
        fechas.append(fecha)

    recorrer(dias, pr.Estado(par["decae"], (par["alfa_toi"],)), set(temporadas), jugador, lambda *a: None,
             par["alfa_toi"])
    salida = {}
    for k, extra in EXTRAS:
        p = par["stats"][k]
        error = lambda peso: [(pr.estadistica(k, c, dict(p, **{extra: peso})) - REALES[k](x)) ** 2 for c, x in casos]
        d = [sin - con for sin, con in zip(error(0.0), error(1.0))]
        salida[k, extra] = (sum(d) / len(d), intervalo(fechas, d))
    return salida


def informe_control(c):
    lineas = ["¿Aporta? (positivo = mejora; solo se usa si todo el intervalo es positivo)"]
    for (k, extra), (media, (bajo, alto)) in c.items():
        que = "corregir por arena" if extra == "arena" else "power play aparte"
        lineas.append("  %-9s %-19s mejora %+.5f, entre %+.5f y %+.5f" % (k, que, media, bajo, alto))
    return "\n".join(lineas)


def principal(argv, raiz=util.RAIZ, hablar=util.hablar):
    db = historial.abrir(raiz)
    try:
        if ev.faltantes(db):
            hablar("Falta historial o está a medias. Corre primero Cargar_NHL.cmd.")
            return 1
        hablar("Leyendo jugadores...")
        dias = pr.cargar(db)
    finally:
        db.close()
    if "--ajustar" in argv:
        par = ajustar(dias, hablar)
    else:
        par = json.loads(PARAMETROS.read_text(encoding="utf-8"))
    hablar("Examinando (puede tardar un par de minutos)...")
    extras = control(dias, par, ev.EXAMEN)
    if "--ajustar" in argv:  # regla 6 del plan: lo que no demuestra que ayuda, se apaga
        for (k, extra), (_, (bajo, _alto)) in extras.items():
            if bajo <= 0:
                par["stats"][k][extra] = 0.0
    res = examinar(dias, par, ev.EXAMEN)
    if "--ajustar" in argv:
        par["usar"] = {k: gana(f) for k, f in res.items()}
        PARAMETROS.write_text(json.dumps(par, indent=1) + "\n", encoding="utf-8")
        hablar("Ajustes guardados en " + PARAMETROS.name)
    hablar("Error cuadrático medio: menos es mejor. Intervalo positivo = Duela gana.")
    hablar(informe(res, "Examen 2023-24 a 2025-26", par["usar"]))
    if any(d[1] in ev.NUEVA for d in dias):
        hablar("\n" + informe(examinar(dias, par, ev.NUEVA), "Partidos nuevos 2026-27"))
    hablar("\n" + informe_control(extras))
    hablar("\nSupone que se sabe quién juega. No mide nada contra casas: todo es práctica.")
    return 0


if __name__ == "__main__":
    util.hablar("== NHL: proyecciones de jugador ==")
    sys.exit(principal(sys.argv[1:]))
