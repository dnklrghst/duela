"""Soccer S3: examen del modelo de esquinas. Lo abren Cargar_SOCCER.cmd y Modelo_SOCCER.cmd.

  python -m sports.soccer.evaluar_esquinas             examina con lo guardado en parametros_esquinas.json
  python -m sports.soccer.evaluar_esquinas --ajustar   vuelve a elegir (SOLO con temporadas hasta 2022-23)
"""
import json
import math
import statistics
import sys
from datetime import date
from pathlib import Path

from core import util
from sports.soccer import esquinas as q, historial, modelo as m
from sports.soccer.evaluar import (EXAMEN, NUEVA, ULTIMA_AJUSTE, intervalo, media, mejorar, perdida, razon)
from sports.soccer.ligas import LIGAS

AQUI = Path(__file__)
PARAMETROS = AQUI.with_name("parametros_esquinas.json")
REJILLA = {"k": (0.001, 0.002, 0.003, 0.005, 0.007, 0.01, 0.015), "arrastre": (0.5, 0.65, 0.8, 0.9, 1.0),
           "peso_esquinas": (0.0, 0.2, 0.4, 0.6, 0.8, 1.0), "pausa": (0.65, 0.8, 0.9, 1.0),
           "favorito": (0.0, 0.05, 0.1, 0.16, 0.23, 0.3, 0.4, 0.5), "liga_n": (150, 300, 600, 1200, 2400),
           "nivel": (0.0, 0.25, 0.5, 0.75, 1.0)}
INICIO = {"k": 0.005, "arrastre": 0.8, "peso_esquinas": 0.6, "pausa": 1.0, "favorito": 0.1, "liga_n": 600, "nivel": 0.0}
REJILLA_EQUIPO = (10, 19, 28, 38, 57, 76)
REJILLA_R = (6, 9, 12, 18, 25, 40, 70, 150, None)
MIN_AJUSTE = 400      # partidos para poder ajustar una liga con sus propios datos
MIN_EXAMEN = 300      # sin tantos en el examen no se activa nada
REFERENCIAS = ("Liga", "Equipo")
MERCADOS = ["total %.1f" % t for t in q.LINEAS_TOTAL] + ["equipo %.1f" % t for t in q.LINEAS_EQUIPO]


def indices_ajuste(partidos):
    """Desde la segunda temporada con esquinas (la primera es arranque) hasta 2022-23."""
    if not partidos:
        return []
    primera = partidos[0]["temporada"]
    return [i for i, p in enumerate(partidos) if primera < p["temporada"] <= ULTIMA_AJUSTE]


def reales(p):
    return p["esquinas_local"], p["esquinas_visita"]


def error_media(partidos, esperados, idx):
    """Error de los promedios (verosimilitud Poisson); menos es mejor."""
    return sum(e - x * math.log(e) for i in idx for e, x in zip(esperados[i], reales(partidos[i]))) / len(idx)


def elegir_r(partidos, esperados, idx):
    """(r por equipo, r del total) que mejor describen cuánto varían."""
    def error(r, total):
        s = 0.0
        for i in idx:
            pares = [(sum(esperados[i]), sum(reales(partidos[i])))] if total else zip(esperados[i], reales(partidos[i]))
            for e, x in pares:
                s -= math.log(max(1e-12, q.distribucion(e, r)[min(x, q.MAXIMO)]))
        return s
    return (min(REJILLA_R, key=lambda r: error(r, False)), min(REJILLA_R, key=lambda r: error(r, True)))


def ajustar_liga(partidos, rejilla=REJILLA, inicio=INICIO):
    """None si no hay suficientes partidos viejos para ajustar."""
    vistos = [p for p in partidos if p["temporada"] <= ULTIMA_AJUSTE]
    idx = indices_ajuste(vistos)
    if len(idx) < MIN_AJUSTE:
        return None

    def medir(conf):
        return error_media(vistos, q.recorrer(vistos, conf)[0], idx)

    conf = mejorar(inicio, rejilla, medir)
    minimo = inicio.get("minimo", 1.0)
    # Punto de partida de los ascendidos
    for _ in range(2):
        esperados = q.recorrer(vistos, conf)[0]
        estado, nuevos = q.Estado(conf), []
        for grupo in m.por_fecha(vistos):
            estado.avanzar(grupo[0]["temporada"], grupo[0]["fecha"])
            nuevos += [(estado.es_nuevo(p["local"]), estado.es_nuevo(p["visita"])) for p in grupo]
            for p in grupo:
                estado.actualizar(p, estado.esperados(p["local"], p["visita"], p["ventaja"]))
        como_goles = [dict(p, goles_local=p["esquinas_local"], goles_visita=p["esquinas_visita"]) for p in vistos]
        conf["asc_ataque"] = round(conf.get("asc_ataque", 0) + 0.7 * razon(como_goles, esperados, idx, nuevos), 4)
        conf["asc_defensa"] = round(conf.get("asc_defensa", 0) + 0.7 * razon(como_goles, esperados, idx, nuevos, True), 4)
    conf = mejorar(conf, rejilla, medir, 1)

    equipo_n = min(REJILLA_EQUIPO, key=lambda n: error_media(
        vistos, [r["equipo"] for r in q.referencias(vistos, n, minimo)], idx))
    ref = q.referencias(vistos, equipo_n, minimo)
    par = {"modelo": conf, "equipo_n": equipo_n}
    par["r_equipo"], par["r_total"] = elegir_r(vistos, q.recorrer(vistos, conf)[0], idx)
    # las referencias tienen su propia dispersión: comparación pareja
    par["r_liga"] = elegir_r(vistos, [r["liga"] for r in ref], idx)
    par["r_ref_equipo"] = elegir_r(vistos, [r["equipo"] for r in ref], idx)
    return par


def prestado(pares):
    """Ajustes para una liga sin historia suficiente: la mitad (mediana) de las demás."""
    def mediana(valores):
        return statistics.median_low([1e9 if v is None else v for v in valores])

    def limpio(v):
        return None if v == 1e9 else v

    par = {"modelo": {k: mediana([p["modelo"][k] for p in pares]) for k in pares[0]["modelo"]},
           "equipo_n": mediana([p["equipo_n"] for p in pares]), "prestado": True}
    for k in ("r_equipo", "r_total"):
        par[k] = limpio(mediana([p[k] for p in pares]))
    par["r_liga"] = [limpio(mediana([p["r_liga"][i] for p in pares])) for i in (0, 1)]
    par["r_ref_equipo"] = [limpio(mediana([p["r_ref_equipo"][i] for p in pares])) for i in (0, 1)]
    return par


def mercados(el, ev, r_equipo, r_total):
    total, local, visita = (q.distribucion(el + ev, r_total), q.distribucion(el, r_equipo),
                            q.distribucion(ev, r_equipo))
    return {"total": {t: q.linea(total, t)[0] for t in q.LINEAS_TOTAL},
            "local": {t: q.linea(local, t)[0] for t in q.LINEAS_EQUIPO},
            "visita": {t: q.linea(visita, t)[0] for t in q.LINEAS_EQUIPO}}


def error_mercado(merc, p, mercado):
    tipo, x = mercado.split()
    x = float(x)
    if tipo == "total":
        return perdida(merc["total"][x], sum(reales(p)) > x)
    return (perdida(merc["local"][x], p["esquinas_local"] > x)
            + perdida(merc["visita"][x], p["esquinas_visita"] > x)) / 2


def examinar_liga(partidos, par, temporadas):
    idx = [i for i, p in enumerate(partidos) if p["temporada"] in temporadas]
    if not idx:
        return None
    esperados = q.recorrer(partidos, par["modelo"])[0]
    ref = q.referencias(partidos, par["equipo_n"])
    merc = {"Modelo": {i: mercados(*esperados[i], par["r_equipo"], par["r_total"]) for i in idx},
            "Liga": {i: mercados(*ref[i]["liga"], *par["r_liga"]) for i in idx},
            "Equipo": {i: mercados(*ref[i]["equipo"], *par["r_ref_equipo"]) for i in idx}}
    g = [partidos[i] for i in idx]
    res = {"partidos": len(g), "temporadas": sorted({p["temporada"] for p in g}), "mercados": {},
           # error medio en número de esquinas, para decirlo en palabras
           "fallo": {"Modelo": media([abs(sum(esperados[i]) - sum(reales(partidos[i]))) for i in idx]),
                     "Liga": media([abs(sum(ref[i]["liga"]) - sum(reales(partidos[i]))) for i in idx]),
                     "Equipo": media([abs(sum(ref[i]["equipo"]) - sum(reales(partidos[i]))) for i in idx])}}
    for mercado in MERCADOS:
        columnas = {n: [error_mercado(merc[n][i], partidos[i], mercado) for i in idx] for n in merc}
        fila = {n: {"error": media(v)} for n, v in columnas.items()}
        for n in REFERENCIAS:
            difs = [b - a for a, b in zip(columnas["Modelo"], columnas[n])]
            fila[n].update(mejora=media(difs), ic90=intervalo(g, difs))
        tipo, x = mercado.split()
        x = float(x)
        lados = ("total",) if tipo == "total" else ("local", "visita")
        dicho = [merc["Modelo"][i][l][x] for i in idx for l in lados]
        paso = [(sum(reales(p)) if l == "total" else p["esquinas_" + l]) > x for p in g for l in lados]
        fila["dicho"], fila["paso"] = 100 * media(dicho), 100 * media(paso)
        # Regla fijada antes del examen: gana a las DOS referencias con todo el intervalo, con bastantes partidos
        fila["activo"] = (len(g) >= MIN_EXAMEN and not par.get("prestado")
                          and all(fila[n]["ic90"][0] > 0 for n in REFERENCIAS))
        res["mercados"][mercado] = fila
    # Calibración del total por tramos: cuando dijo X%, ¿qué pasó?
    tramos = {}
    for i in idx:
        for x in q.LINEAS_TOTAL:
            d = merc["Modelo"][i]["total"][x]
            t = tramos.setdefault(int(min(d, 0.999) * 10), [0, 0.0, 0])
            t[0] += 1
            t[1] += d
            t[2] += sum(reales(partidos[i])) > x
    res["tramos"] = {k: (v[0], 100 * v[1] / v[0], 100 * v[2] / v[0]) for k, v in sorted(tramos.items())}
    return res


def marcas_descanso(partidos):
    """(local, visita): ¿jugó en la liga hace 3 días o menos?"""
    ultimo, salida = {}, []
    for p in partidos:
        d = date.fromisoformat(p["fecha"])
        salida.append(tuple(int(e in ultimo and (d - ultimo[e]).days <= m.DESCANSO_CORTO)
                            for e in (p["local"], p["visita"])))
        ultimo[p["local"]] = ultimo[p["visita"]] = d
    return salida


def probar_factores(todos, par, temporadas=EXAMEN):
    """¿Cada dato cruzado mejora el examen? Error con y sin él, todas las ligas juntas (positivo = mejora)."""
    nombres = ("favorito (modelo de goles)", "tiros totales", "descanso")
    difs, usados = {k: [] for k in nombres}, {k: [] for k in nombres}
    for liga, partidos in todos.items():
        if par[liga].get("prestado"):
            continue
        conf = par[liga]["modelo"]
        idx = [i for i, p in enumerate(partidos) if p["temporada"] in temporadas]
        base = q.recorrer(partidos, conf)[0]
        sin_favorito = q.recorrer(partidos, dict(conf, favorito=0.0))[0]
        sin_tiros = q.recorrer(partidos, dict(conf, peso_esquinas=1.0))[0]
        # el efecto del descanso se mide con temporadas viejas y se prueba en las del examen
        marcas, viejos = marcas_descanso(partidos), indices_ajuste(partidos)
        como_goles = [dict(p, goles_local=p["esquinas_local"], goles_visita=p["esquinas_visita"]) for p in partidos]
        efecto = [razon(como_goles, base, viejos, marcas, rival) for rival in (False, True)]
        for i in idx:
            con = [base[i][j] * math.exp(efecto[0] * marcas[i][j] + efecto[1] * marcas[i][1 - j]) for j in (0, 1)]
            actual = error_media(partidos, base, [i])
            for nombre, mejora in ((nombres[0], error_media(partidos, sin_favorito, [i]) - actual),
                                   (nombres[1], error_media(partidos, sin_tiros, [i]) - actual),
                                   (nombres[2], actual - error_media(partidos, {i: con}, [i]))):
                difs[nombre].append(mejora)
                usados[nombre].append(dict(partidos[i], liga=liga))
    return {k: (len(v), media(v), intervalo(usados[k], v)) for k, v in difs.items() if v}


def informe_liga(liga, res, titulo):
    if not res:
        return "%s: sin partidos para %s." % (LIGAS[liga][0], titulo)
    lineas = ["%s · %s: %d partidos. Falla en el total por %.2f esquinas en promedio (promedio de liga %.2f, "
              "del equipo %.2f)." % (LIGAS[liga][0], titulo, res["partidos"], res["fallo"]["Modelo"],
                                     res["fallo"]["Liga"], res["fallo"]["Equipo"]),
              "  mercado       Modelo   Liga    Equipo   dijo/pasó    estado"]
    for mercado, f in res["mercados"].items():
        lineas.append("  %-12s %7.4f %7.4f %7.4f  %5.1f/%5.1f%%  %s" % (
            mercado, f["Modelo"]["error"], f["Liga"]["error"], f["Equipo"]["error"], f["dicho"], f["paso"],
            "ACTIVO" if f["activo"] else "no demostrado"))
    return "\n".join(lineas)


def principal(argv, raiz=util.RAIZ, hablar=util.hablar, parametros=PARAMETROS, goles=None):
    goles = goles or json.loads(AQUI.with_name("parametros.json").read_text(encoding="utf-8"))["ligas"]
    db = historial.abrir(raiz)
    try:
        todos = {liga: q.cargar_partidos(db, liga, goles[liga]["modelo"]) for liga in LIGAS}
    finally:
        db.close()
    dicho = []

    def decir(texto):
        dicho.append(texto)
        hablar(texto)

    if not any(todos.values()):
        decir("SOCCER: no hay esquinas en el historial. Corre primero Cargar_SOCCER.cmd.")
        return 1
    if "--ajustar" in argv:
        par = {}
        for liga, partidos in todos.items():
            hablar("Ajustando esquinas de %s..." % LIGAS[liga][0])
            par[liga] = ajustar_liga(partidos)
        propios = [p for p in par.values() if p]
        if not propios:
            decir("SOCCER: ninguna liga tiene historial suficiente de esquinas para ajustar.")
            return 1
        for liga in par:
            if not par[liga]:
                par[liga] = prestado(propios)
                decir("SOCCER aviso: %s sin historia suficiente de esquinas: ajustes prestados, todo apagado."
                      % LIGAS[liga][0])
    else:
        par = json.loads(Path(parametros).read_text(encoding="utf-8"))["ligas"]
    resultados = {}
    for liga, partidos in todos.items():
        resultados[liga] = examinar_liga(partidos, par[liga], EXAMEN)
        decir("\n" + informe_liga(liga, resultados[liga], "examen"))
        nueva = examinar_liga(partidos, par[liga], NUEVA)
        if nueva:
            decir(informe_liga(liga, nueva, "partidos nuevos 2026"))
    activos = {liga: [k for k, f in r["mercados"].items() if f["activo"]] for liga, r in resultados.items() if r}
    decir("\nMercados de esquinas activos: %d de %d." % (sum(map(len, activos.values())), len(LIGAS) * len(MERCADOS)))
    if "--ajustar" in argv:
        Path(parametros).write_text(json.dumps({"ligas": par, "activos": activos}, indent=1) + "\n", encoding="utf-8")
    decir("\n¿Mejora el examen cada dato? (positivo = sí)")
    for nombre, (n, mejora, ic) in probar_factores(todos, par).items():
        decir("  %-28s %+.5f (entre %+.5f y %+.5f), %d partidos" % (nombre, mejora, ic[0], ic[1], n))
    decir("No hay momios viejos de esquinas: NO se sabe si esto le gana a las casas. Todo es práctica.")
    (Path(raiz) / "datos" / "soccer_examen_esquinas.txt").write_text("\n".join(dicho) + "\n", encoding="utf-8")
    hablar("SOCCER: resultado guardado en datos\\soccer_examen_esquinas.txt")
    return 0


if __name__ == "__main__":
    util.hablar("== SOCCER: modelo de esquinas contra referencias ==")
    sys.exit(principal(sys.argv[1:]))
