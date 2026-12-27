"""Soccer S2: examen del modelo de goles contra referencias. Lo abre Modelo_SOCCER.cmd.

  python -m sports.soccer.evaluar             examina con los ajustes guardados en parametros.json
  python -m sports.soccer.evaluar --ajustar   vuelve a elegirlos (SOLO con temporadas hasta 2022-23) y los guarda
"""
import json
import math
import random
import sys
from datetime import date
from pathlib import Path

from core import util
from sports.soccer import historial, modelo as m
from sports.soccer.ligas import LIGAS

ULTIMA_AJUSTE = 2022            # temporada 2022-23
EXAMEN = (2023, 2024, 2025)
NUEVA = (2026,)
PARAMETROS = Path(__file__).with_name("parametros.json")

REJILLA = {"k": (0.008, 0.012, 0.018, 0.025, 0.035, 0.05, 0.07), "arrastre": (0.6, 0.7, 0.8, 0.9, 1.0),
           "peso_goles": (0.15, 0.3, 0.45, 0.65, 0.85, 1.0), "pausa": (0.65, 0.8, 0.9, 1.0)}
INICIO = {"k": 0.025, "arrastre": 0.8, "peso_goles": 0.45, "pausa": 1.0}
REJILLA_ELO = {"k": (3, 5, 8, 12, 18, 26), "casa": (0, 20, 40, 65, 90), "arrastre": (0.65, 0.8, 0.95, 1.0),
               "nuevo": (60, 0, -60, -120, -180, -240)}
REJILLA_EQUIPO = (10, 19, 28, 38, 57, 76, 114)
REJILLA_RHO = [x / 100 for x in range(-16, 9, 1)]
REFERENCIAS = ("Liga", "Equipo", "Elo")
MERCADOS = (["total %.1f" % t for t in m.LINEAS_TOTAL] + ["equipo %.1f" % t for t in m.LINEAS_EQUIPO])


def media(x):
    return sum(x) / len(x)


def perdida(prob, real):
    """Pérdida logarítmica: castiga estar muy seguro y fallar. Menos es mejor."""
    prob = max(1e-6, min(1 - 1e-6, prob))
    return -math.log(prob if real else 1 - prob)


def indices_ajuste(partidos):
    """Partidos para ajustar: desde la segunda temporada guardada (la primera es arranque) hasta 2022-23."""
    primera = partidos[0]["temporada"]
    return [i for i, p in enumerate(partidos) if primera < p["temporada"] <= ULTIMA_AJUSTE]


def nll_goles(partidos, esperados, indices):
    total = 0.0
    for i in indices:
        for esperado, goles in zip(esperados[i], (partidos[i]["goles_local"], partidos[i]["goles_visita"])):
            total += esperado - goles * math.log(esperado)
    return total / len(indices)


def mejorar(conf, rejilla, medir, vueltas=3):
    """Cambia un ajuste a la vez y se queda con lo que baje el error."""
    conf, mejor = dict(conf), medir(conf)
    for _ in range(vueltas):
        cambio = False
        for nombre, valores in rejilla.items():
            for v in valores:
                if v != conf[nombre]:
                    error = medir(dict(conf, **{nombre: v}))
                    if error < mejor - 1e-6:
                        mejor, conf[nombre], cambio = error, v, True
        if not cambio:
            break
    return conf


def razon(partidos, esperados, indices, marcas, lado_rival=False):
    """log(goles reales / esperados) en los casos marcados contra el resto, frenado si hay pocos casos."""
    si, no, n = [0.0, 0.0], [0.0, 0.0], 0
    for i in indices:
        for j in (0, 1):
            marca = marcas[i][1 - j if lado_rival else j]
            grupo = si if marca else no
            grupo[0] += partidos[i]["goles_local" if j == 0 else "goles_visita"]
            grupo[1] += esperados[i][j]
            n += bool(marca)
    if not (si[0] and si[1] and no[0] and no[1]):
        return 0.0
    return round(math.log((si[0] / si[1]) / (no[0] / no[1])) * n / (n + 500), 4)


def marcas_de(partidos, conf):
    """Por partido: (descanso corto local, visita) y (ascendido local, visita)."""
    estado, descanso, nuevos = m.Estado(conf), [], []
    for grupo in m.por_fecha(partidos):
        estado.avanzar(grupo[0]["temporada"], grupo[0]["fecha"])
        antes = [estado.esperados(p["local"], p["visita"], p["fecha"]) for p in grupo]
        for p in grupo:
            descanso.append((estado.corto(p["local"], p["fecha"]), estado.corto(p["visita"], p["fecha"])))
            nuevos.append((estado.es_nuevo(p["local"]), estado.es_nuevo(p["visita"])))
        for p, x in zip(grupo, antes):
            estado.actualizar(p, x)
    return descanso, nuevos


def ajustar_liga(partidos):
    """Elige todo mirando únicamente partidos hasta 2022-23."""
    vistos = [p for p in partidos if p["temporada"] <= ULTIMA_AJUSTE]
    idx = indices_ajuste(vistos)

    def medir(conf):
        return nll_goles(vistos, m.recorrer(vistos, conf)[0], idx)

    # Sin tiros a puerta en el ajuste no hay con qué elegir su peso: se usan solo goles
    con_tiros = sum(vistos[i]["puerta_local"] is not None for i in idx) >= 500
    rejilla = dict(REJILLA, peso_goles=REJILLA["peso_goles"] if con_tiros else (1.0,))
    conf = mejorar(dict(INICIO, peso_goles=INICIO["peso_goles"] if con_tiros else 1.0), rejilla, medir)

    # Punto de partida de los ascendidos: lo que anotan y reciben contra un equipo "promedio" en esa liga
    for _ in range(3):
        esperados = m.recorrer(vistos, conf)[0]
        _, nuevos = marcas_de(vistos, conf)
        conf["asc_ataque"] = round(conf.get("asc_ataque", 0) + 0.7 * razon(vistos, esperados, idx, nuevos), 4)
        conf["asc_defensa"] = round(conf.get("asc_defensa", 0) + 0.7 * razon(vistos, esperados, idx, nuevos, True), 4)
    conf = mejorar(conf, rejilla, medir, 2)

    esperados = m.recorrer(vistos, conf)[0]
    descanso, _ = marcas_de(vistos, conf)
    medido = {"desc_ataque": razon(vistos, esperados, idx, descanso),
              "desc_defensa": razon(vistos, esperados, idx, descanso, True)}

    def nll_marcador(rho):
        total = 0.0
        for i in idx:
            gl, gv = vistos[i]["goles_local"], vistos[i]["goles_visita"]
            if gl <= 1 and gv <= 1:  # la constante de normalización de tau es 1
                total -= math.log(max(1e-6, m.tau(gl, gv, *esperados[i], rho)))
        return total

    conf["rho"] = min(REJILLA_RHO, key=nll_marcador)

    # Referencia Elo: sus propios ajustes y cuántos goles vale su ventaja
    def pendiente_elo(filas):
        c = 0.0
        for _ in range(12):
            g = h = 0.0
            for i in idx:
                d, casa, fuera = filas[i]
                for base, signo, goles in ((casa, 1, vistos[i]["goles_local"]), (fuera, -1, vistos[i]["goles_visita"])):
                    esperado = base * math.exp(signo * c * d)
                    g += (goles - esperado) * signo * d
                    h += esperado * d * d
            c += g / h if h else 0.0
        return c

    def medir_elo(conf_elo):
        filas = m.elo(vistos, conf_elo)
        c = pendiente_elo(filas)
        return nll_goles(vistos, {i: esperados_elo(filas[i], c) for i in idx}, idx)

    conf_elo = mejorar({"k": 12, "casa": 65, "arrastre": 0.8, "nuevo": -60}, REJILLA_ELO, medir_elo, 6)
    conf_elo["goles"] = round(pendiente_elo(m.elo(vistos, conf_elo)), 4)
    def medir_equipo(n):
        ref = m.referencias(vistos, n)
        return nll_goles(vistos, {i: ref[i]["equipo"] for i in idx}, idx)

    return {"modelo": conf, "elo": conf_elo, "equipo_n": min(REJILLA_EQUIPO, key=medir_equipo),
            "con_tiros": con_tiros, "descanso_medido": medido}


def esperados_elo(fila, c):
    d, casa, fuera = fila
    return (max(0.15, casa * math.exp(c * d)), max(0.15, fuera * math.exp(-c * d)))


def sin_margen(*momios):
    """Probabilidades del mercado quitando su margen. None si falta algún momio."""
    if any(x is None for x in momios):
        return None
    inversos = [1 / x for x in momios]
    return [v / sum(inversos) for v in inversos]


def probabilidades(partidos, par):
    """{nombre: [mercados por partido]} para el modelo y las tres referencias."""
    conf = par["modelo"]
    esperados = m.recorrer(partidos, conf)[0]
    ref = m.referencias(partidos, par.get("equipo_n", m.EQUIPO_N))
    filas = m.elo(partidos, par["elo"])
    return {"Modelo": esperados, "Liga": [r["liga"] for r in ref], "Equipo": [r["equipo"] for r in ref],
            "Elo": [esperados_elo(f, par["elo"]["goles"]) for f in filas]}


def errores_mercado(mercados, p, mercado):
    """Pérdida de un partido en un mercado; en 'equipo' se promedian local y visita."""
    tipo, linea = mercado.split()
    linea = float(linea)
    if tipo == "total":
        return perdida(mercados["total"][linea], p["goles_local"] + p["goles_visita"] > linea)
    return (perdida(mercados["local"][linea], p["goles_local"] > linea)
            + perdida(mercados["visita"][linea], p["goles_visita"] > linea)) / 2


def intervalo(partidos, difs, veces=1000):
    """IC 90% de la mejora, remuestreando semanas completas."""
    bloques = {}
    for p, d in zip(partidos, difs):
        b = bloques.setdefault((p.get("liga"), date.fromisoformat(p["fecha"]).isocalendar()[:2]), [0.0, 0])
        b[0] += d
        b[1] += 1
    bloques = list(bloques.values())
    azar = random.Random(7)
    medias = []
    for _ in range(veces):
        muestra = azar.choices(bloques, k=len(bloques))
        medias.append(sum(s for s, _ in muestra) / sum(n for _, n in muestra))
    medias.sort()
    return medias[int(veces * 0.05)], medias[int(veces * 0.95) - 1]


def examinar_liga(partidos, par, temporadas):
    idx = [i for i, p in enumerate(partidos) if p["temporada"] in temporadas]
    if not idx:
        return None
    esperados = probabilidades(partidos, par)
    rho = par["modelo"]["rho"]
    merc = {n: {i: m.mercados(m.matriz(*v[i], rho if n == "Modelo" else 0.0)) for i in idx}
            for n, v in esperados.items()}
    g = [partidos[i] for i in idx]
    res = {"partidos": len(g), "temporadas": sorted({p["temporada"] for p in g}), "mercados": {}}
    for mercado in MERCADOS:
        columnas = {n: [errores_mercado(merc[n][i], partidos[i], mercado) for i in idx] for n in merc}
        fila = {n: {"error": media(v)} for n, v in columnas.items()}
        for n in REFERENCIAS:
            difs = [b - a for a, b in zip(columnas["Modelo"], columnas[n])]
            fila[n].update(mejora=media(difs), ic90=intervalo(g, difs))
        tipo, linea = mercado.split()
        linea = float(linea)
        if tipo == "total":
            dicho = [merc["Modelo"][i]["total"][linea] for i in idx]
            paso = [p["goles_local"] + p["goles_visita"] > linea for p in g]
        else:
            dicho = [merc["Modelo"][i][lado][linea] for i in idx for lado in ("local", "visita")]
            paso = [p["goles_" + lado] > linea for p in g for lado in ("local", "visita")]
        fila["dicho"], fila["paso"] = 100 * media(dicho), 100 * media(paso)
        # Regla fijada antes del examen: activo solo si gana a las TRES referencias con todo el intervalo
        fila["activo"] = all(fila[n]["ic90"][0] > 0 for n in REFERENCIAS)
        res["mercados"][mercado] = fila

    # Momios históricos: solo como vara
    res["momios"] = {}
    for nombre, campos in (("total 2.5", ("momio_over25", "momio_under25")),
                           ("ganador 3 vías", ("momio_local", "momio_empate", "momio_visita"))):
        dif_modelo, dif_mercado, usados = [], [], []
        for i in idx:
            p = partidos[i]
            probs = sin_margen(*(p[c] for c in campos))
            if not probs:
                continue
            usados.append(p)
            if nombre == "total 2.5":
                real = p["goles_local"] + p["goles_visita"] > 2.5
                dif_modelo.append(perdida(merc["Modelo"][i]["total"][2.5], real))
                dif_mercado.append(perdida(probs[0], real))
            else:
                r = 0 if p["goles_local"] > p["goles_visita"] else 1 if p["goles_local"] == p["goles_visita"] else 2
                dif_modelo.append(perdida(merc["Modelo"][i]["tres"][r], True))
                dif_mercado.append(perdida(probs[r], True))
        if usados:
            difs = [b - a for a, b in zip(dif_modelo, dif_mercado)]
            res["momios"][nombre] = {"partidos": len(usados), "modelo": media(dif_modelo),
                                     "mercado": media(dif_mercado), "ic90": intervalo(usados, difs)}
    return res


def error_goles(esperados, p):
    return sum(esperados[j] - p[c] * math.log(esperados[j]) for j, c in enumerate(("goles_local", "goles_visita")))


def probar_factores(todos, par, temporadas=EXAMEN):
    """¿Cada factor mejora el examen? Compara con y sin él, en todas las ligas juntas (positivo = mejora)."""
    nombres = ("descanso", "ascendidos", "tiros a puerta", "corrección de marcadores bajos")
    difs, usados = {k: [] for k in nombres}, {k: [] for k in nombres}
    for liga, partidos in todos.items():
        conf = par[liga]["modelo"]
        idx = [i for i, p in enumerate(partidos) if p["temporada"] in temporadas]
        base = m.recorrer(partidos, conf)[0]

        def anotar(nombre, i, mejora):
            difs[nombre].append(mejora)
            usados[nombre].append(dict(partidos[i], liga=liga))

        con_descanso = m.recorrer(partidos, dict(conf, **par[liga]["descanso_medido"]))[0]
        sin_ascendidos = m.recorrer(partidos, dict(conf, asc_ataque=0.0, asc_defensa=0.0))[0]
        sin_tiros = m.recorrer(partidos, dict(conf, peso_goles=1.0))[0] if par[liga]["con_tiros"] else None
        for i in idx:
            p = partidos[i]
            anotar("descanso", i, error_goles(base[i], p) - error_goles(con_descanso[i], p))
            anotar("ascendidos", i, error_goles(sin_ascendidos[i], p) - error_goles(base[i], p))
            if sin_tiros:
                anotar("tiros a puerta", i, error_goles(sin_tiros[i], p) - error_goles(base[i], p))
            gl, gv = p["goles_local"], p["goles_visita"]
            if gl <= m.MAX_GOLES and gv <= m.MAX_GOLES:
                anotar("corrección de marcadores bajos", i,
                       math.log(m.matriz(*base[i], conf["rho"])[gl][gv]) - math.log(m.matriz(*base[i])[gl][gv]))
    return {k: {"partidos": len(v), "mejora": media(v), "ic90": intervalo(usados[k], v)} for k, v in difs.items() if v}


def informe_liga(liga, res, titulo):
    if not res:
        return "%s: sin partidos para %s." % (m.nombre(liga), titulo)
    anios = ", ".join("%d" % a if liga == "ARG" else "%d-%02d" % (a, (a + 1) % 100) for a in res["temporadas"])
    lineas = ["%s · %s (%s): %d partidos" % (m.nombre(liga), titulo, anios, res["partidos"]),
              "  mercado       Modelo   Liga    Equipo  Elo    dijo/pasó    estado"]
    for mercado, f in res["mercados"].items():
        lineas.append("  %-12s %7.4f %7.4f %7.4f %7.4f %5.1f/%5.1f%%  %s" % (
            mercado, f["Modelo"]["error"], f["Liga"]["error"], f["Equipo"]["error"], f["Elo"]["error"], f["dicho"],
            f["paso"], "ACTIVO" if f["activo"] else "no demostrado"))
    for nombre, f in res["momios"].items():
        lineas.append("  Vara (momios históricos) %s, %d partidos: Modelo %.4f, mercado %.4f%s" % (
            nombre, f["partidos"], f["modelo"], f["mercado"],
            "  (gana el mercado)" if f["ic90"][1] < 0 else ""))
    return "\n".join(lineas)


def cargar_todo(raiz):
    db = historial.abrir(raiz)
    try:
        return {liga: m.cargar_partidos(db, liga) for liga in LIGAS}
    finally:
        db.close()


def principal(argv, raiz=util.RAIZ, hablar=util.hablar, parametros=PARAMETROS):
    todos = cargar_todo(raiz)
    dicho, pantalla = [], hablar

    def hablar(texto):  # lo mismo que sale en pantalla queda en un archivo para mandarlo
        dicho.append(texto)
        pantalla(texto)

    faltan = [m.nombre(k) for k, v in todos.items() if not v]
    if faltan:
        hablar("SOCCER: falta historial de %s. Corre primero Cargar_SOCCER.cmd." % ", ".join(faltan))
        return 1
    if "--ajustar" in argv:
        par = {}
        for liga, partidos in todos.items():
            hablar("Ajustando %s..." % m.nombre(liga))
            par[liga] = ajustar_liga(partidos)
    else:
        par = json.loads(Path(parametros).read_text(encoding="utf-8"))["ligas"]
    resultados = {}
    for liga, partidos in todos.items():
        resultados[liga] = examinar_liga(partidos, par[liga], EXAMEN)
        hablar("\n" + informe_liga(liga, resultados[liga], "examen"))
        nueva = examinar_liga(partidos, par[liga], NUEVA)
        if nueva:
            hablar(informe_liga(liga, nueva, "partidos nuevos"))
    factores = probar_factores(todos, par)
    hablar("\n¿Mejora el examen cada factor? (positivo = sí; las 11 ligas juntas)")
    for nombre, f in factores.items():
        hablar("  %-32s %+.5f (entre %+.5f y %+.5f), %d partidos" % (nombre, f["mejora"], *f["ic90"], f["partidos"]))
    if "--ajustar" in argv:
        activos = {liga: [k for k, f in r["mercados"].items() if f["activo"]] for liga, r in resultados.items() if r}
        Path(parametros).write_text(json.dumps({"ligas": par, "activos": activos}, indent=1) + "\n",
                                    encoding="utf-8")
        hablar("Ajustes guardados en " + Path(parametros).name)
    hablar("\nNada de esto demuestra ventaja contra el mercado. Todo es práctica.")
    informe = Path(raiz) / "datos" / "soccer_examen.txt"
    informe.write_text("\n".join(dicho) + "\n", encoding="utf-8")
    pantalla("SOCCER: resultado guardado en datos\\soccer_examen.txt")
    return 0


if __name__ == "__main__":
    util.hablar("== SOCCER: modelo de goles contra referencias ==")
    sys.exit(principal(sys.argv[1:]))
