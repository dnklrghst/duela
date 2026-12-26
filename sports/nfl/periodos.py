"""NFL P6: puntos por equipo, primera mitad y cuartos. Todo es "práctica": no hay líneas históricas de periodos.

Puntos por equipo: salen de la distribución de margen y total del partido (fase 5), así que cuadran con ella.
Mitades y cuartos: se parte de los marcadores que de verdad salen en la NFL (0, 3, 7, 10... y empates) y se inclinan
hasta que el promedio coincide con la parte del partido que toca a ese periodo. No se usa curva normal.
Ajuste 2016-2022, examen 2023-2025.

  python -m sports.nfl.periodos              examen (usa parametros_periodos.json)
  python -m sports.nfl.periodos --ajustar    vuelve a ajustar, examina y escribe el informe (unos minutos)
"""
import json
import math
import random
import sys
from pathlib import Path

from core import util
from sports.nfl import ajustes, historial, modelo as m, probabilidades as pr

PARAMETROS = Path(__file__).with_name("parametros_periodos.json")
INFORME = Path(__file__).with_name("INFORME_PERIODOS.md")
PERIODOS = ("m1", "m2", "c1", "c2", "c3", "c4")
CUARTOS = PERIODOS[2:]
NOMBRES = {"p": "Partido (puntos por equipo)", "m1": "1ª mitad", "m2": "2ª mitad (sin tiempo extra)", "c1": "1er cuarto", "c2": "2º cuarto",
           "c3": "3er cuarto", "c4": "4º cuarto"}
FUENTES = ("linea", "duela")
MAXIMO_EQUIPO, MAXIMO_PERIODO = 75, 56
MEZCLA = 200          # partidos "de relleno" para que un marcador nunca visto no quede en cero
MERCADOS = ("ganador", "diferencia", "total", "equipo")
TOLERANCIA = 0.03     # o dos errores de muestreo, lo que sea mayor


# ---------- puntos por equipo ----------

def conjunta(margen, total, pesos, vueltas=10):
    """{(local, visita): probabilidad} que respeta las distribuciones de margen y total del partido."""
    impar_m = sum(p for k, p in margen.items() if k % 2)
    impar_t = sum(p for k, p in total.items() if k % 2)
    # margen y total siempre son los dos pares o los dos nones: se igualan antes de cruzarlos
    total = {k: p * (impar_m / impar_t if k % 2 else (1 - impar_m) / (1 - impar_t)) for k, p in total.items()}
    ms = [(k, p) for k, p in margen.items() if p >= 2e-5]
    ts = [(k, p) for k, p in total.items() if p >= 2e-5]
    donde_m, donde_t = {k: i for i, (k, _) in enumerate(ms)}, {k: i for i, (k, _) in enumerate(ts)}
    marcadores, v, im, it = [], [], [], []
    for t, pt in ts:
        for d, pm in ms:
            h, a = (t + d) // 2, (t - d) // 2
            if (t + d) % 2 == 0 and 0 <= a <= MAXIMO_EQUIPO and 0 <= h <= MAXIMO_EQUIPO:
                marcadores.append((h, a))
                v.append(pm * pt * pesos[h] * pesos[a])
                im.append(donde_m[d])
                it.append(donde_t[t])
    for _ in range(vueltas):
        for objetivo, indice in ((ms, im), (ts, it)):
            suma = [0.0] * len(objetivo)
            for i, x in zip(indice, v):
                suma[i] += x
            factor = [p / s if s else 0.0 for (_, p), s in zip(objetivo, suma)]
            v = [x * factor[i] for i, x in zip(indice, v)]
    s = sum(v)
    return {marcador: x / s for marcador, x in zip(marcadores, v)}


def medias(conj):
    """(puntos esperados del local, de la visita)."""
    return sum(h * p for (h, a), p in conj.items()), sum(a * p for (h, a), p in conj.items())


def marginales(conj):
    """Distribuciones de local, visita, margen y total: {resultado: probabilidad}."""
    salida = {"local": {}, "visita": {}, "margen": {}, "total": {}}
    for (h, a), p in conj.items():
        for nombre, k in (("local", h), ("visita", a), ("margen", h - a), ("total", h + a)):
            salida[nombre][k] = salida[nombre].get(k, 0) + p
    return salida


def del_partido(centro_m, centro_t, fuente, prob, pesos):
    """Marcadores posibles del partido desde un margen y total esperados (según la línea o según Duela)."""
    sigma = "sigma_duela" if fuente == "duela" else "sigma"
    mar, tot = prob["margen"], prob["total"]
    return conjunta(pr.distribucion(centro_m, mar[sigma], mar["pesos"]),
                    pr.distribucion(centro_t, tot[sigma], tot["pesos"], True), pesos)


# ---------- mitades y cuartos ----------

def base_periodo(marcadores):
    """De los marcadores (local, visita) vistos en un periodo a una tabla suavizada."""
    n = len(marcadores)
    tope = max(max(h, a) for h, a in marcadores)
    vistos, solo_h, solo_a = {}, {}, {}
    for h, a in marcadores:
        vistos[h, a] = vistos.get((h, a), 0) + 1
        solo_h[h] = solo_h.get(h, 0) + 1
        solo_a[a] = solo_a.get(a, 0) + 1
    return [[round((vistos.get((h, a), 0) + MEZCLA * solo_h.get(h, 0) * solo_a.get(a, 0) / n / n) / (n + MEZCLA), 7)
             for a in range(min(tope, MAXIMO_PERIODO) + 1)] for h in range(min(tope, MAXIMO_PERIODO) + 1)]


def inclinar(base, media_local, media_visita, vueltas=20):
    """La tabla base reponderada para que sus promedios sean los pedidos. {(local, visita): probabilidad}."""
    celdas = [(h, a, p) for h, fila in enumerate(base) for a, p in enumerate(fila) if p > 2e-6]
    x = y = 0.0
    salida = {}
    for _ in range(vueltas):
        pesos = [p * math.exp(x * h + y * a) for h, a, p in celdas]
        s = sum(pesos)
        salida = {(h, a): w / s for (h, a, _), w in zip(celdas, pesos)}
        mh, ma = medias(salida)
        vh = sum((h - mh) ** 2 * p for (h, a), p in salida.items())
        va = sum((a - ma) ** 2 * p for (h, a), p in salida.items())
        cov = sum((h - mh) * (a - ma) * p for (h, a), p in salida.items())
        det = vh * va - cov * cov
        dh, da = media_local - mh, media_visita - ma
        if det <= 0 or (abs(dh) < 1e-4 and abs(da) < 1e-4):
            break
        x += max(-0.2, min(0.2, (va * dh - cov * da) / det))
        y += max(-0.2, min(0.2, (vh * da - cov * dh) / det))
    return salida


def del_periodo(total, margen, coef, base):
    a, b = coef
    return inclinar(base, max((a * total + b * margen) / 2, 0.15), max((a * total - b * margen) / 2, 0.15))


def todos(centro_m, centro_t, fuente, prob, par):
    """{periodo: marcadores posibles}, con "p" para el partido completo."""
    partido = del_partido(centro_m, centro_t, fuente, prob, par["pesos_equipo"])
    h, a = medias(partido)
    salida = {"p": partido}
    for q in PERIODOS:
        salida[q] = del_periodo(h + a, h - a, par["coef"][fuente][q], par["base"][q])
    return salida


# ---------- apuestas (docs/nfl.js repite estas cuentas; hay una prueba que las compara) ----------

def cuentas(marg, apuesta, linea=0.0):
    """(gana, pierde, se devuelve). marg: lo que devuelve marginales().
    apuesta: local3, visita3, empate (sin línea); local, visita (con línea); mas, menos;
    local_mas, local_menos, visita_mas, visita_menos (puntos de un equipo)."""
    if apuesta == "empate":
        g = marg["margen"].get(0, 0)
        return g, 1 - g, 0.0
    if apuesta in ("local3", "visita3"):
        s = 1 if apuesta == "local3" else -1
        g = sum(p for k, p in marg["margen"].items() if s * k > 0)
        return g, 1 - g, 0.0
    if apuesta in ("local", "visita"):
        return pr.del_lado(marg["margen"], linea, 1 if apuesta == "local" else -1)
    nombre, _, lado = apuesta.rpartition("_")
    return pr.total_lado(marg[nombre or "total"], linea, lado == "mas")


# ---------- lo que va a la página ----------

def comprimir(dist, corte=5e-5):
    """[primer resultado, [probabilidades]] sin las colas que no cambian nada."""
    utiles = [k for k, p in dist.items() if p >= corte]
    return [min(utiles), [round(dist.get(k, 0), 4) for k in range(min(utiles), max(utiles) + 1)]]


def para_pagina(juego, prob, par):
    centros = {"duela": (juego["margen"], juego["total_duela"])}
    if juego["linea"]:
        centros["linea"] = (-juego["linea"]["spread_local"], juego["linea"]["total"])
    salida = {}
    for fuente, (cm, ct) in centros.items():
        salida[fuente] = {}
        for q, conj in todos(cm, ct, fuente, prob, par).items():
            esperado = medias(conj)
            nombres = ("local", "visita") if q == "p" else ("local", "visita", "margen", "total")
            marg = marginales(conj)
            salida[fuente][q] = {"esp": [round(x, 2) for x in esperado], **{n: comprimir(marg[n]) for n in nombres}}
    return salida


# ---------- ajuste y examen ----------

def casos(db, par, temporadas):
    """Por partido: centros (línea y Duela), marcador final y por periodo."""
    partidos = m.cargar_partidos(db)
    elo = m.elo(partidos, par["elo"])
    var = ajustes.variables(partidos, ajustes.datos(db), par["bajas"]["conf"])
    car = m.caracteristicas(partidos, m.cargar_jugadas(db, par["modelo"]["limite_wp"]), par["modelo"])
    cuartos = {f[0]: f[1:] for f in db.execute("SELECT game_id,h1,a1,h2,a2,h3,a3,h4,a4 FROM periodos")}
    salida = []
    for p in partidos:
        g = p["game_id"]
        if p["season"] not in temporadas or g not in cuartos or p["spread_line"] is None or p["total_line"] is None:
            continue
        h1, a1, h2, a2, h3, a3, h4, a4 = cuartos[g]
        salida.append({
            "id": g,
            "centros": {"linea": (p["spread_line"], p["total_line"]),
                        "duela": (ajustes.margen(elo[g], var[g], par["bajas"]["coef"]),
                                  m.proyectar(car[g], par["coef"])[1])},
            "real": {"p": (p["home_score"], p["away_score"]), "m1": (h1 + h2, a1 + a2),
                     "m2": (h3 + h4, a3 + a4), "c1": (h1, a1),
                     "c2": (h2, a2), "c3": (h3, a3), "c4": (h4, a4)}})
    return salida


def pesos_de_equipo(lista, prob, suavizado=8):
    """Cuántas veces más (o menos) sale cada puntaje de equipo de lo que saldría sin mirar el futbol americano."""
    plano = [1.0] * (MAXIMO_EQUIPO + 1)
    visto, esperado, cache = {}, {}, {}
    for c in lista:
        cm, ct = c["centros"]["linea"]
        if (cm, ct) not in cache:
            cache[cm, ct] = marginales(del_partido(cm, ct, "linea", prob, plano))
        for nombre, real in zip(("local", "visita"), c["real"]["p"]):
            visto[real] = visto.get(real, 0) + 1
            for k, p in cache[cm, ct][nombre].items():
                esperado[k] = esperado.get(k, 0) + p
    return [round((visto.get(k, 0) + suavizado) / (esperado.get(k, 0) + suavizado), 3) if esperado.get(k, 0) > 1
            else 1.0 for k in range(MAXIMO_EQUIPO + 1)]


def ajustar(lista, prob):
    pesos = pesos_de_equipo(lista, prob)
    par = {"pesos_equipo": pesos, "coef": {}, "base": {}, "liga": {}}
    cache = {}
    for q in PERIODOS + ("p",):
        reales = [c["real"][q] for c in lista]
        par["liga"][q] = base_periodo(reales)
        if q != "p":
            par["base"][q] = par["liga"][q]
    for fuente in FUENTES:
        esperados = []
        for c in lista:
            llave = (fuente,) + tuple(round(x * 2) / 2 for x in c["centros"][fuente])
            if llave not in cache:
                cache[llave] = medias(del_partido(llave[1], llave[2], fuente, prob, pesos))
            esperados.append(cache[llave])
        par["coef"][fuente] = {}
        for q in PERIODOS:
            a = sum(sum(c["real"][q]) for c in lista) / sum(h + v for h, v in esperados)
            b = (sum((h - v) * (c["real"][q][0] - c["real"][q][1]) for (h, v), c in zip(esperados, lista))
                 / sum((h - v) ** 2 for h, v in esperados))
            par["coef"][fuente][q] = [a, b]
        # los cuatro cuartos suman exactamente el partido (el tiempo extra, rarísimo, queda repartido)
        coef = par["coef"][fuente]
        for i in (0, 1):
            suma = sum(coef[q][i] for q in CUARTOS)
            for q in CUARTOS:
                coef[q][i] /= suma
            coef["m1"][i] = coef["c1"][i] + coef["c2"][i]
            coef["m2"][i] = coef["c3"][i] + coef["c4"][i]
        coef.update({q: [round(x, 5) for x in coef[q]] for q in PERIODOS})
    return par


def intervalo(diferencias, veces=1000):
    """IC90 del promedio, con semilla fija para que dé siempre lo mismo."""
    azar, n = random.Random(6), len(diferencias)
    medios = sorted(sum(azar.choices(diferencias, k=n)) / n for _ in range(veces))
    return medios[int(veces * 0.05)], medios[int(veces * 0.95)]


def brier(marg_margen, real):
    probs = (sum(p for k, p in marg_margen.items() if k > 0), marg_margen.get(0, 0),
             sum(p for k, p in marg_margen.items() if k < 0))
    paso = (real > 0, real == 0, real < 0)
    return sum((p - x) ** 2 for p, x in zip(probs, paso))


def revisar(lista, prob, par):
    """Examen. Devuelve {periodo: {fuente: medidas}}."""
    salida = {}
    liga = {}
    for q in ("p",) + PERIODOS:
        liga[q] = {(h, a): p for h, fila in enumerate(par["liga"][q]) for a, p in enumerate(fila) if p > 0}
    cache = {}
    for fuente in FUENTES:
        pred = []
        for c in lista:
            llave = (fuente,) + tuple(round(x * 2) / 2 for x in c["centros"][fuente])
            if llave not in cache:
                cache[llave] = {q: (medias(x), marginales(x))
                                for q, x in todos(llave[1], llave[2], fuente, prob, par).items()}
            pred.append(cache[llave])
        for q in ("p",) + PERIODOS:
            med_liga, marg_liga = medias(liga[q]), marginales(liga[q])
            error, ref, br, br_ref = [], [], [], []
            puntos = {mercado: [] for mercado in MERCADOS}   # (mercado) -> {(prueba): [(dijo, pasó)]}
            grupos = {}
            for x, c in zip(pred, lista):
                (mh, ma), marg = x[q]
                h, a = c["real"][q]
                error.append((abs(mh - h) + abs(ma - a)) / 2)
                ref.append((abs(med_liga[0] - h) + abs(med_liga[1] - a)) / 2)
                br.append(brier(marg["margen"], h - a))
                br_ref.append(brier(marg_liga["margen"], h - a))
                for apuesta, paso in (("local3", h > a), ("visita3", a > h), ("empate", h == a)):
                    dijo = cuentas(marg, apuesta)[0]
                    grupos.setdefault(("ganador", apuesta), []).append((dijo, paso))
                    if apuesta != "empate":
                        grupos.setdefault(("ganador", "banda %d0" % min(9, int(dijo * 10))), []).append((dijo, paso))
                for corr in (-3, 0, 3):
                    li = math.floor(mh - ma + corr) + 0.5
                    grupos.setdefault(("diferencia", corr), []).append(
                        (cuentas(marg, "local", -li)[0], h - a > li))
                    li = max(0.5, math.floor(mh + ma + corr) + 0.5)
                    grupos.setdefault(("total", corr), []).append((cuentas(marg, "mas", li)[0], h + a > li))
                    for nombre, media, real in (("local", mh, h), ("visita", ma, a)):
                        li = max(0.5, math.floor(media + corr) + 0.5)
                        grupos.setdefault(("equipo", corr), []).append(
                            (cuentas(marg, nombre + "_mas", li)[0], real > li))
            for (mercado, prueba), g in grupos.items():
                if len(g) < 100:
                    continue
                dijo = sum(d for d, _ in g) / len(g)
                paso = sum(p for _, p in g) / len(g)
                margen_error = max(TOLERANCIA, 2 * math.sqrt(dijo * (1 - dijo) / len(g)))
                puntos[mercado].append((str(prueba), dijo, paso, len(g), abs(dijo - paso) <= margen_error))
            mejora = [r - e for r, e in zip(ref, error)]
            mejora_br = [r - e for r, e in zip(br_ref, br)]
            salida.setdefault(q, {})[fuente] = {
                "n": len(lista), "error": sum(error) / len(error), "ref": sum(ref) / len(ref),
                "mejora_ic": intervalo(mejora), "brier": sum(br) / len(br), "brier_ref": sum(br_ref) / len(br_ref),
                "brier_ic": intervalo(mejora_br), "puntos": puntos,
                "calibrado": {mercado: all(t[4] for t in puntos[mercado]) for mercado in MERCADOS}}
    return salida


def informe(r):
    t = ["# Puntos por equipo, primera mitad y cuartos NFL: examen 2023-2025", "",
         "Ajuste 2016-2022. Referencia: el promedio de la liga en ese periodo (igual para todos los partidos).",
         "No hay líneas históricas de periodos: esto **no** mide ventaja. Todo es práctica.", "",
         "## Error en puntos por equipo (menos es mejor)", "",
         "| Periodo | Según | Duela | Referencia | Mejora (IC90) |", "|---|---|---|---|---|"]
    for q, x in r.items():
        for f in FUENTES:
            d = x[f]
            t.append("| %s | %s | %.3f | %.3f | %+.3f a %+.3f |" % (
                NOMBRES[q], "línea" if f == "linea" else "Duela", d["error"], d["ref"], *d["mejora_ic"]))
    t += ["", "## Quién gana el periodo: error de Brier a tres resultados (menos es mejor)", "",
          "| Periodo | Según | Duela | Referencia | Mejora (IC90) |", "|---|---|---|---|---|"]
    for q, x in r.items():
        for f in FUENTES:
            d = x[f]
            t.append("| %s | %s | %.4f | %.4f | %+.4f a %+.4f |" % (
                NOMBRES[q], "línea" if f == "linea" else "Duela", d["brier"], d["brier_ref"], *d["brier_ic"]))
    t += ["", "## Calibración", "",
          "Calibrado = cada prueba con 100+ casos sale a menos de 3 puntos (o dos errores de muestreo) de lo dicho, "
          "en las dos cuentas.", "",
          "| Periodo | Mercado | Calibrado | Peor prueba desde Duela: dijo / pasó |", "|---|---|---|---|"]
    for q, x in r.items():
        for mercado in MERCADOS:
            todas = [p for f in FUENTES for p in x[f]["puntos"][mercado]]
            peor = max(x["duela"]["puntos"][mercado], key=lambda p: abs(p[1] - p[2]))
            t.append("| %s | %s | %s | %.1f%% / %.1f%% |" % (
                NOMBRES[q], mercado, "sí" if all(p[4] for p in todas) else "**NO**", 100 * peor[1], 100 * peor[2]))
    t += ["", "## Empates (desde la línea)", "", "| Periodo | Dijo | Pasó |", "|---|---|---|"]
    for q, x in r.items():
        for p in x["linea"]["puntos"]["ganador"]:
            if p[0] == "empate":
                t.append("| %s | %.1f%% | %.1f%% |" % (NOMBRES[q], 100 * p[1], 100 * p[2]))
    return "\n".join(t) + "\n"


def calibrado(r):
    return {q: {mercado: all(x[f]["calibrado"][mercado] for f in FUENTES) for mercado in MERCADOS}
            for q, x in r.items()}


def principal(argumentos, raiz=util.RAIZ):
    prob_par = json.loads(pr.PARAMETROS.read_text(encoding="utf-8"))
    db = historial.abrir(raiz)
    try:
        hay = db.execute("SELECT COUNT(DISTINCT season) FROM periodos WHERE season BETWEEN ? AND ?",
                         (pr.AJUSTE[0], pr.EXAMEN[-1])).fetchone()[0]
        if hay < len(pr.AJUSTE) + len(pr.EXAMEN):
            util.hablar("Faltan los marcadores por cuarto. Corre Cargar_NFL.cmd (esta vez vuelve a bajar todo).")
            return 1
        util.hablar("Calculando (tarda unos minutos)...")
        if "--ajustar" in argumentos:
            par = ajustar(casos(db, prob_par, pr.AJUSTE), prob_par["prob"])
        else:
            par = json.loads(PARAMETROS.read_text(encoding="utf-8"))
        r = revisar(casos(db, prob_par, pr.EXAMEN), prob_par["prob"], par)
    finally:
        db.close()
    texto = informe(r)
    if "--ajustar" in argumentos:
        par["calibrado"] = calibrado(r)
        PARAMETROS.write_text(json.dumps(par, separators=(",", ":")), encoding="utf-8")
        INFORME.write_text(texto, encoding="utf-8")
    util.hablar(texto)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
