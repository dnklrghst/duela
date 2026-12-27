"""Soccer S4: examen de resultado, mitades y tarjetas. Lo abren Cargar_SOCCER.cmd y Modelo_SOCCER.cmd.

  python -m sports.soccer.evaluar_mercados             examina con lo guardado en parametros_mercados.json
  python -m sports.soccer.evaluar_mercados --ajustar   vuelve a elegir (SOLO con temporadas hasta 2022-23)

Los mercados de resultado usan los ajustes de goles (parametros.json): corre primero sports.soccer.evaluar.
Regla (la misma de siempre): un mercado se activa solo si le gana a TODAS sus referencias con todo el intervalo.
"""
import json
import math
import statistics
import sys
from pathlib import Path

from core import util
from sports.soccer import esquinas as q, evaluar as g, evaluar_esquinas as ge, historial, mercados as s, modelo as m
from sports.soccer.ligas import LIGAS

AQUI = Path(__file__)
PARAMETROS = AQUI.with_name("parametros_mercados.json")
MIN_AJUSTE = 1000      # partidos con descanso para ajustar una mitad con datos de la propia liga
MIN_EXAMEN = 300
REJILLA_MITAD = {"k": (0.003, 0.005, 0.008, 0.012, 0.018, 0.025, 0.035, 0.05), "arrastre": (0.6, 0.7, 0.8, 0.9, 1.0),
                 "pausa": (0.5, 0.65, 0.8, 0.9, 1.0)}
INICIO_MITAD = {"k": 0.018, "arrastre": 0.8, "pausa": 1.0, "peso_goles": 1.0}
REJILLA_RHO = [x / 100 for x in range(-30, 21)]
REJILLA_EQUIPO = g.REJILLA_EQUIPO + (190, 300, 450)
REJILLA_TARJETAS = dict(ge.REJILLA, peso_esquinas=(1.0,),
                        favorito=(-0.5, -0.4, -0.3, -0.23, -0.16, -0.1, -0.05, 0.0, 0.05, 0.1))
INICIO_TARJETAS = dict(ge.INICIO, peso_esquinas=1.0, favorito=-0.1, minimo=s.PISO_TARJETAS)

RESULTADO = ("tres", "doble", "sin empate", "handicap", "ambos")
MITAD = RESULTADO + ("total 0.5", "total 1.5", "total 2.5", "equipo 0.5", "equipo 1.5")
TARJETAS = (["total %.1f" % t for t in s.TARJETAS_TOTAL] + ["equipo %.1f" % t for t in s.TARJETAS_EQUIPO])


def cual(a, b):
    return 0 if a > b else 1 if a == b else 2


def medir_resultado(pred, p, mercado):
    """(pérdida, lo que dijo, lo que pasó) de un partido; None si ese partido no cuenta (se devolvió)."""
    a, b = p["goles_local"], p["goles_visita"]
    r = cual(a, b)
    if mercado == "tres":
        return g.perdida(pred["tres"][r], True), pred["tres"][0], r == 0
    if mercado == "doble":  # local o empate, visita o empate, cualquiera gana
        t = pred["tres"]
        errores = [g.perdida(1 - t[i], r != i) for i in (0, 1, 2)]
        return g.media(errores), 1 - t[2], r != 2
    if mercado == "sin empate":
        if r == 1:
            return None
        x = pred["tres"][0] / max(1e-9, 1 - pred["tres"][1])
        return g.perdida(x, r == 0), x, r == 0
    if mercado == "handicap":
        usados = []
        for h, (gana, dev) in pred["handicap"].items():
            if a - b + h:
                x = gana / max(1e-9, 1 - dev)
                usados.append((g.perdida(x, a - b + h > 0), x, a - b + h > 0))
        return tuple(g.media(c) for c in zip(*usados)) if usados else None
    return g.perdida(pred["ambos"], a > 0 and b > 0), pred["ambos"], a > 0 and b > 0


def medir_mitad(pred, p, mercado):
    if mercado in RESULTADO:
        return medir_resultado(pred, p, mercado)
    tipo, x = mercado.split()
    x = float(x)
    if tipo == "total":
        real = p["goles_local"] + p["goles_visita"] > x
        return g.perdida(pred["total"][x], real), pred["total"][x], real
    usados = [(g.perdida(pred[l][x], p["goles_" + l] > x), pred[l][x], p["goles_" + l] > x)
              for l in ("local", "visita")]
    return tuple(g.media(c) for c in zip(*usados))


def medir_tarjetas(pred, p, mercado):
    tipo, x = mercado.split()
    x = float(x)
    if tipo == "total":
        real = p["esquinas_local"] + p["esquinas_visita"] > x
        return g.perdida(pred["total"][x], real), pred["total"][x], real
    usados = [(g.perdida(pred[l][x], p["esquinas_" + l] > x), pred[l][x], p["esquinas_" + l] > x)
              for l in ("local", "visita")]
    return tuple(g.media(c) for c in zip(*usados))


def comparar(partidos, idx, preds, mercados_, medir, apagado):
    """{mercado: errores, mejora contra cada referencia, dijo/pasó, activo}. preds = {nombre: {i: predicción}}."""
    salida = {}
    for mercado in mercados_:
        filas = {n: {i: medir(v[i], partidos[i], mercado) for i in idx} for n, v in preds.items()}
        usados = [i for i in idx if filas["Modelo"][i] is not None]
        if not usados:
            continue
        cuales = [partidos[i] for i in usados]
        columnas = {n: [f[i][0] for i in usados] for n, f in filas.items()}
        fila = {n: {"error": g.media(v)} for n, v in columnas.items()}
        for n in preds:
            if n != "Modelo":
                difs = [b - a for a, b in zip(columnas["Modelo"], columnas[n])]
                fila[n].update(mejora=g.media(difs), ic90=g.intervalo(cuales, difs))
        fila["n"] = len(usados)
        fila["dicho"] = 100 * g.media([filas["Modelo"][i][1] for i in usados])
        fila["paso"] = 100 * g.media([filas["Modelo"][i][2] for i in usados])
        fila["activo"] = (not apagado and len(usados) >= MIN_EXAMEN
                          and all(fila[n]["ic90"][0] > 0 for n in preds if n != "Modelo"))
        salida[mercado] = fila
    return salida


def examinar_resultado(partidos, par, temporadas):
    idx = [i for i, p in enumerate(partidos) if p["temporada"] in temporadas]
    if not idx:
        return {}
    esperados = g.probabilidades(partidos, par)
    rho = par["modelo"]["rho"]
    preds = {n: {i: s.resultado(m.matriz(*v[i], rho if n == "Modelo" else 0.0)) for i in idx}
             for n, v in esperados.items()}
    return comparar(partidos, idx, preds, RESULTADO, medir_resultado, False)


def pred_mitad(x, y, rho):
    mat = m.matriz(x, y, rho)
    n = len(mat)

    def mas_de(pares, linea):
        return max(0.0, min(1.0, sum(v for k, v in pares if k > linea)))

    total = [(i + j, mat[i][j]) for i in range(n) for j in range(n)]
    local, visita = [(i, sum(mat[i])) for i in range(n)], [(j, sum(f[j] for f in mat)) for j in range(n)]
    return dict(s.resultado(mat), total={t: mas_de(total, t) for t in (0.5, 1.5, 2.5)},
                local={t: mas_de(local, t) for t in (0.5, 1.5)}, visita={t: mas_de(visita, t) for t in (0.5, 1.5)})


def elo_mitad(mitad, ref_mitad, enteros, par_goles):
    """Referencia Elo de una mitad: lo que el Elo espera del partido, por la parte de los goles que en esa liga
    caen en la mitad (medida solo con lo anterior)."""
    pred = g.probabilidades(enteros, par_goles)["Elo"]
    liga = m.referencias(enteros)
    completo = {(p["fecha"], p["local"]): (pred[i], liga[i]["liga"]) for i, p in enumerate(enteros)}
    salida = []
    for p, r in zip(mitad, ref_mitad):
        (x, y), (c, f) = completo[(p["fecha"], p["local"])]
        salida.append((max(0.05, x * r["liga"][0] / max(c, 0.1)), max(0.05, y * r["liga"][1] / max(f, 0.1))))
    return salida


def examinar_mitad(partidos, par, temporadas, enteros, par_goles):
    idx = [i for i, p in enumerate(partidos) if p["temporada"] in temporadas]
    if not idx:
        return {}
    esperados = m.recorrer(partidos, par["modelo"])[0]
    ref = m.referencias(partidos, par["equipo_n"])
    rho = par["modelo"]["rho"]
    preds = {"Modelo": {i: pred_mitad(*esperados[i], rho) for i in idx},
             "Liga": {i: pred_mitad(*ref[i]["liga"], 0.0) for i in idx},
             "Equipo": {i: pred_mitad(*ref[i]["equipo"], 0.0) for i in idx}}
    elo = elo_mitad(partidos, ref, enteros, par_goles)
    preds["Elo"] = {i: pred_mitad(*elo[i], 0.0) for i in idx}
    return comparar(partidos, idx, preds, MITAD, medir_mitad, par.get("prestado"))


def examinar_tarjetas(partidos, par, temporadas):
    idx = [i for i, p in enumerate(partidos) if p["temporada"] in temporadas]
    if not idx:
        return {}
    esperados = q.recorrer(partidos, par["modelo"])[0]
    ref = q.referencias(partidos, par["equipo_n"], s.PISO_TARJETAS)

    def de(x, y, r_equipo, r_total):
        total, local, visita = q.distribucion(x + y, r_total), q.distribucion(x, r_equipo), q.distribucion(y, r_equipo)
        return {"total": {t: q.linea(total, t)[0] for t in s.TARJETAS_TOTAL},
                "local": {t: q.linea(local, t)[0] for t in s.TARJETAS_EQUIPO},
                "visita": {t: q.linea(visita, t)[0] for t in s.TARJETAS_EQUIPO}}

    preds = {"Modelo": {i: de(*esperados[i], par["r_equipo"], par["r_total"]) for i in idx},
             "Liga": {i: de(*ref[i]["liga"], *par["r_liga"]) for i in idx},
             "Equipo": {i: de(*ref[i]["equipo"], *par["r_ref_equipo"]) for i in idx}}
    return comparar(partidos, idx, preds, TARJETAS, medir_tarjetas, par.get("prestado"))


def ajustar_mitad(partidos):
    """None si la liga no tiene suficientes marcadores al descanso viejos."""
    vistos = [p for p in partidos if p["temporada"] <= g.ULTIMA_AJUSTE]
    idx = g.indices_ajuste(vistos) if vistos else []
    if len(idx) < MIN_AJUSTE:
        return None

    def medir(conf):
        return g.nll_goles(vistos, m.recorrer(vistos, conf)[0], idx)

    conf = g.mejorar(INICIO_MITAD, REJILLA_MITAD, medir)
    for _ in range(3):
        esperados = m.recorrer(vistos, conf)[0]
        _, nuevos = g.marcas_de(vistos, conf)
        conf["asc_ataque"] = round(conf.get("asc_ataque", 0) + 0.7 * g.razon(vistos, esperados, idx, nuevos), 4)
        conf["asc_defensa"] = round(conf.get("asc_defensa", 0) + 0.7 * g.razon(vistos, esperados, idx, nuevos, True), 4)
    conf = g.mejorar(conf, REJILLA_MITAD, medir, 2)
    esperados = m.recorrer(vistos, conf)[0]

    def nll_marcador(rho):
        total = 0.0
        for i in idx:
            a, b = vistos[i]["goles_local"], vistos[i]["goles_visita"]
            if a <= 1 and b <= 1:
                total -= math.log(max(1e-6, m.tau(a, b, *esperados[i], rho)))
        return total

    conf["rho"] = min(REJILLA_RHO, key=nll_marcador)

    def medir_equipo(n):
        ref = m.referencias(vistos, n)
        return g.nll_goles(vistos, {i: ref[i]["equipo"] for i in idx}, idx)

    return {"modelo": conf, "equipo_n": min(REJILLA_EQUIPO, key=medir_equipo)}


def prestada_mitad(pares):
    mediana = statistics.median_low
    return {"modelo": {k: mediana([p["modelo"][k] for p in pares]) for k in pares[0]["modelo"]},
            "equipo_n": mediana([p["equipo_n"] for p in pares]), "prestado": True}


def completar(par, prestar, que, decir):
    propios = [p for p in par.values() if p]
    if not propios:
        return {}
    for liga in par:
        if not par[liga]:
            par[liga] = prestar(propios)
            decir("SOCCER aviso: %s sin historia suficiente de %s: ajustes prestados, todo apagado."
                  % (LIGAS[liga][0], que))
    return par


def informe(titulo, res):
    if not res:
        return "%s: sin partidos para el examen." % titulo
    lineas = [titulo, "  mercado       Modelo   Liga    Equipo  Elo    dijo/pasó   partidos  estado"]
    for mercado, f in res.items():
        elo = "%7.4f" % f["Elo"]["error"] if "Elo" in f else "      -"
        lineas.append("  %-12s %7.4f %7.4f %7.4f %s %5.1f/%5.1f%% %8d  %s" % (
            mercado, f["Modelo"]["error"], f["Liga"]["error"], f["Equipo"]["error"], elo, f["dicho"], f["paso"],
            f["n"], "ACTIVO" if f["activo"] else "no demostrado"))
    return "\n".join(lineas)


def principal(argv, raiz=util.RAIZ, hablar=util.hablar, parametros=PARAMETROS, goles=None):
    goles = goles or json.loads(AQUI.with_name("parametros.json").read_text(encoding="utf-8"))["ligas"]
    db = historial.abrir(raiz)
    try:
        partidos = {k: m.cargar_partidos(db, k) for k in LIGAS}
        mitades = {t: {k: s.cargar_mitad(db, k, t) for k in LIGAS} for t in s.MITADES}
        tarjetas = {k: s.cargar_tarjetas(db, k, goles[k]["modelo"]) for k in LIGAS}
    finally:
        db.close()
    if not all(partidos.values()):
        hablar("SOCCER: falta historial. Corre primero Cargar_SOCCER.cmd.")
        return 1
    dicho = []

    def decir(texto):
        dicho.append(texto)
        hablar(texto)

    if "--ajustar" in argv:
        par = {}
        for t in s.MITADES:
            hablar("Ajustando la %s mitad..." % ("primera" if t == "1t" else "segunda"))
            par[t] = completar({k: ajustar_mitad(v) for k, v in mitades[t].items()}, prestada_mitad,
                               "marcador al descanso", decir)
        hablar("Ajustando tarjetas...")
        par["tj"] = completar({k: ge.ajustar_liga(v, REJILLA_TARJETAS, INICIO_TARJETAS) for k, v in tarjetas.items()},
                              ge.prestado, "tarjetas", decir)
    else:
        par = json.loads(Path(parametros).read_text(encoding="utf-8"))["ligas"]
    activos, examen = {}, {}
    for liga, v in LIGAS.items():
        activos[liga], examen[liga] = [], {}
        bloques = [("", "resultado", examinar_resultado, partidos[liga], goles[liga], ())]
        for t in s.MITADES:
            if liga in par[t]:
                bloques.append((t + " ", "%s mitad" % ("1ª" if t == "1t" else "2ª"), examinar_mitad,
                                mitades[t][liga], par[t][liga], (partidos[liga], goles[liga])))
        if liga in par["tj"]:
            bloques.append(("tj ", "tarjetas", examinar_tarjetas, tarjetas[liga], par["tj"][liga], ()))
        for prefijo, nombre, examinar, datos, p, extra in bloques:
            res = examinar(datos, p, g.EXAMEN, *extra)
            decir("\n" + informe("%s · examen de %s" % (v[0], nombre), res))
            nueva = examinar(datos, p, g.NUEVA, *extra)
            if nueva:
                decir(informe("%s · partidos nuevos 2026 de %s" % (v[0], nombre), nueva))
            for mercado, f in res.items():
                examen[liga][prefijo + mercado] = [round(f["dicho"], 1), round(f["paso"], 1)]
                if f["activo"]:
                    activos[liga].append(prefijo + mercado)
    total = sum(map(len, examen.values()))
    decir("\nMercados de resultado, mitades y tarjetas activos: %d de %d examinados."
          % (sum(map(len, activos.values())), total))
    decir("No hay momios viejos de estos mercados: NO se sabe si esto le gana a las casas. Todo es práctica.")
    if "--ajustar" in argv:
        Path(parametros).write_text(json.dumps({"ligas": par, "activos": activos, "examen": examen}, indent=1) + "\n",
                                    encoding="utf-8")
    (Path(raiz) / "datos" / "soccer_examen_mercados.txt").write_text("\n".join(dicho) + "\n", encoding="utf-8")
    hablar("SOCCER: resultado guardado en datos\\soccer_examen_mercados.txt")
    return 0


if __name__ == "__main__":
    util.hablar("== SOCCER: resultado, mitades y tarjetas contra referencias ==")
    sys.exit(principal(sys.argv[1:]))
