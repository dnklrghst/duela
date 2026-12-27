"""NHL H6: de la proyección de un jugador a la probabilidad de pasar una línea. Lo abre Modelo_NHL.cmd.

  python -m sports.nhl.probabilidad_jugadores             examina con parametros_probabilidades.json
  python -m sports.nhl.probabilidad_jugadores --ajustar   vuelve a elegir la distribución (SOLO 2017-2023) y guarda

Para cada estadística se prueban tres formas: Poisson, binomial negativa y empírica (lo que de verdad hicieron
jugadores con una proyección parecida). Se elige la que mejor explica 2022-2023 ajustada con 2017-2021, y luego se
ajusta con 2017-2023. Examen (2024-2026) contra dos referencias simples: en qué parte de sus últimos 10 y de sus
últimos 82 partidos el jugador pasó esa misma línea. Un mercado se activa solo si le gana a las dos.
Las líneas del examen son líneas fijas de prueba: NO son líneas de nadie y no hay momios.
"""
import json
import sys
from bisect import bisect_left
from pathlib import Path

from core import util
from sports.nfl.probabilidad_jugadores import banda, conteos
from sports.nhl import evaluar as ev, evaluar_jugadores as ej, historial, proyecciones as pr
from sports.nhl.pagina import mismo

PARAMETROS = Path(__file__).with_name("parametros_probabilidades.json")
INFORME = Path(__file__).with_name("INFORME_PROBABILIDADES.md")

LINEAS = {"tiros": (1.5, 2.5, 3.5), "goles": (0.5, 1.5), "asistencias": (0.5, 1.5), "puntos": (0.5, 1.5, 2.5),
          "bloqueos": (0.5, 1.5, 2.5), "hits": (0.5, 1.5, 2.5, 3.5), "atajadas": (20.5, 24.5, 28.5)}
TIPOS = ("poisson", "binomial", "empirica")   # de la más simple a la más libre
PRIMERO = range(2017, 2022)    # para elegir: se ajusta con estas...
COMPROBAR = range(2022, 2024)  # ...y se comprueba con estas
CAJONES, POR_CAJON = 20, 500
CAL_CASOS, CAL_DIF = 200, 0.03   # se pueden cambiar en config.json, apartado "nhl"


def nombre(stat, linea):
    return "%s %s" % (stat, linea)


# ---------------------------------------------------------------- las tres distribuciones
def ajustar(tipo, casos):
    """casos = [(proyección, lo que hizo)]."""
    casos = sorted((max(mu, 0.001), int(y)) for mu, y in casos)
    if tipo == "empirica":
        n = max(1, min(CAJONES, len(casos) // POR_CAJON))
        cajones = []
        for i in range(n):
            grupo = casos[i * len(casos) // n:(i + 1) * len(casos) // n]
            veces = [0] * (max(y for _, y in grupo) + 1)
            for _, y in grupo:
                veces[y] += 1
            resto, mas = len(grupo), []   # mas[k] = parte que hizo MÁS de k
            for v in veces:
                resto -= v
                mas.append(round(resto / len(grupo), 6))
            cajones.append([round(sum(mu for mu, _ in grupo) / len(grupo), 4), mas])
        return {"tipo": tipo, "cajones": cajones}
    factor = sum(y for _, y in casos) / sum(mu for mu, _ in casos)
    d = {"tipo": tipo, "factor": round(factor, 4)}
    if tipo == "binomial":   # cuánta variación sobra respecto de Poisson
        extra = (sum((y - factor * mu) ** 2 - factor * mu for mu, y in casos)
                 / sum((factor * mu) ** 2 for mu, _ in casos))
        d["extra"] = round(max(extra, 0.0), 4)
    return d


def _mas_que(d, mu, k):
    """Probabilidad de hacer MÁS de k (k entero)."""
    if k < 0:
        return 1.0
    if d["tipo"] != "empirica":
        probs = conteos(max(mu * d["factor"], 0.001), d.get("extra", 0.0), tope=k + 1)
        return min(max(1.0 - sum(probs), 0.0), 1.0)
    cajones = d["cajones"]   # entre dos cajones se mezcla en proporción a la cercanía
    i = bisect_left([c[0] for c in cajones], mu)
    a, b = cajones[max(i - 1, 0)], cajones[min(i, len(cajones) - 1)]
    w = min(max((mu - a[0]) / (b[0] - a[0]), 0.0), 1.0) if b[0] > a[0] else 0.0
    pa, pb = (c[1][k] if k < len(c[1]) else 0.0 for c in (a, b))
    return pa + w * (pb - pa)


def mas_y_empate(d, mu, linea):
    """(probabilidad de pasar la línea, probabilidad de quedar exactamente en ella). d = dist de la estadística."""
    abajo = int(linea // 1)
    mas = _mas_que(d, mu, abajo)
    empate = max(_mas_que(d, mu, abajo - 1) - mas, 0.0) if linea == abajo else 0.0
    return mas, empate


def elegir(primero, comprobar, lineas):
    """(tipo ganador, {tipo: pérdida en los casos de comprobación})."""
    perdidas = {}
    for tipo in TIPOS:
        d = ajustar(tipo, primero)
        perdidas[tipo] = sum(ev.perdida(mas_y_empate(d, mu, l)[0], y > l) for mu, y in comprobar
                             for l in lineas) / (len(comprobar) * len(lineas))
    return min(TIPOS, key=perdidas.get), perdidas


# ---------------------------------------------------------------- los casos
def recoger(dias, par):
    """Camina fecha por fecha con las proyecciones de H5.
    {estadística: [(season, fecha, proyección, real, {línea: (frecuencia últ. 10, frecuencia últ. 82)})]}.
    Las frecuencias solo se calculan para las temporadas de examen y las nuevas."""
    casos = {k: [] for k in LINEAS}
    temporada = {f: s for f, s, _, _ in dias}

    def frecuencias(stat, colas):
        # suavizada: con pocos partidos nunca dice 0% ni 100%
        return {l: tuple((sum(v > l for v in c) + 0.5) / (len(c) + 1) for c in colas) for l in LINEAS[stat]}

    def anotar(stat, fecha, mu, real, colas):
        season = temporada[fecha]
        refs = frecuencias(stat, colas()) if season >= ev.EXAMEN[0] else None
        casos[stat].append((season, fecha, mu, real, refs))

    def jugador(estado, fecha, j, f, alfa):
        x = pr.patinador(estado.componentes(j, f[4], f[5], f[9], alfa), par["stats"])
        for k in pr.STATS:
            anotar(k, fecha, x[k], ej.REALES[k](f[8]),
                   lambda: [[ej.REALES[k](fila) for fila in cola] for cola in (j.rec, j.largo)])

    def portero(estado, fecha, p, f):
        x = pr.atajadas(estado.portero(f[1], f[3], f[4], f[5]), par["atajadas"])
        anotar("atajadas", fecha, x, f[8], lambda: [list(p["rec"]), list(p["largo"])])

    temporadas = set(range(ev.AJUSTE[0], ev.NUEVA[-1] + 1))
    ej.recorrer(dias, pr.Estado(par["decae"], (par["alfa_toi"],)), temporadas, jugador, portero, par["alfa_toi"])
    return casos


def pares(filas, temporadas):
    return [(mu, y) for s, _, mu, y, _ in filas if s in temporadas]


# ---------------------------------------------------------------- examen y calibración
def examinar(casos, dist, temporadas, cal_casos=CAL_CASOS, cal_dif=CAL_DIF):
    """{mercado: resumen}. Pérdida logarítmica: menos es mejor; intervalo positivo = Duela gana."""
    salida = {}
    for stat, filas in casos.items():
        filas = [f for f in filas if f[0] in temporadas and f[4] is not None]
        if not filas:
            continue
        d = dist[stat]
        probs = {}  # proyecciones casi iguales dan lo mismo: no repetir la cuenta
        fechas = [f[1] for f in filas]
        for l in LINEAS[stat]:
            duela, ult10, ult82, bandas = [], [], [], {}
            suma_p = pasaron = 0
            for _, _, mu, y, refs in filas:
                clave = (round(mu, 3), l)
                p = probs.get(clave)
                if p is None:
                    p = probs[clave] = mas_y_empate(d, clave[0], l)[0]
                paso = y > l
                duela.append(ev.perdida(p, paso))
                ult10.append(ev.perdida(refs[l][0], paso))
                ult82.append(ev.perdida(refs[l][1], paso))
                suma_p, pasaron = suma_p + p, pasaron + paso
                lado = p >= 0.5   # calibración del lado que Duela ve más probable
                q = p if lado else 1 - p
                b = bandas.setdefault(banda(q), [0, 0.0, 0])
                b[0], b[1], b[2] = b[0] + 1, b[1] + q, b[2] + (paso if lado else not paso)
            n = len(filas)
            salida[nombre(stat, l)] = {
                "casos": n, "error": sum(duela) / n, "reciente": sum(ult10) / n, "largo": sum(ult82) / n,
                "dicho": suma_p / n, "paso": pasaron / n,
                "ic_reciente": ej.intervalo(fechas, [b - a for a, b in zip(duela, ult10)]),
                "ic_largo": ej.intervalo(fechas, [b - a for a, b in zip(duela, ult82)]),
                "bandas": {k: {"casos": c, "dicho": round(s / c, 3), "real": round(r / c, 3),
                               "calibrado": c >= cal_casos and abs(s / c - r / c) < cal_dif}
                           for k, (c, s, r) in sorted(bandas.items(), key=lambda x: int(x[0]))}}
    return salida


def anotadores(casos, dist, temporadas):
    """[(desde %, casos, dicho, pasó)] de la probabilidad de anotar (1 gol o más)."""
    grupos = {}
    for s, _, mu, y, _ in casos["goles"]:
        if s in temporadas:
            p = mas_y_empate(dist["goles"], mu, 0.5)[0]
            g = grupos.setdefault(min(int(p * 20), 10) * 5, [0, 0.0, 0])
            g[0], g[1], g[2] = g[0] + 1, g[1] + p, g[2] + (y > 0)
    return [(k, n, s / n, r / n) for k, (n, s, r) in sorted(grupos.items())]


def informe(res, titulo, usar=None):
    lineas = [titulo, "%-17s %7s %7s %7s %7s %13s %s" % ("", "casos", "Duela", "últ.10", "últ.82", "dicho/pasó",
                                                        "intervalo vs 10 | vs 82")]
    for k, f in res.items():
        estado = "" if usar is None else "  ACTIVO" if usar.get(k) else "  no"
        lineas.append("%-17s %7d %7.4f %7.4f %7.4f %6.3f/%6.3f %+.4f %+.4f | %+.4f %+.4f%s" % (
            (k, f["casos"], f["error"], f["reciente"], f["largo"], f["dicho"], f["paso"])
            + tuple(f["ic_reciente"]) + tuple(f["ic_largo"]) + (estado,)))
    return "\n".join(lineas)


def informe_bandas(res):
    lineas = ["Calibración del lado más probable: dijo / pasó (casos). * = no cumple: no usar para picks."]
    for k, f in res.items():
        lineas.append("%-17s %s" % (k, "  ".join("%.0f/%.0f (%d)%s" % (100 * b["dicho"], 100 * b["real"], b["casos"],
                                                                        "" if b["calibrado"] else "*")
                                                  for b in f["bandas"].values())))
    return "\n".join(lineas)


def informe_anotadores(tabla):
    return "\n".join(["Anotador (1 gol o más): dijo / pasó"] + [
        "  desde %2d%%: %5.1f%% / %5.1f%%  (%d)" % (k, 100 * d, 100 * r, n) for k, n, d, r in tabla])


# ---------------------------------------------------------------- partidos por jugarse (para H7)
def ids_fuera(estado, equipo, bajas):
    """Empareja los lesionados de ESPN [[nombre, posición, estado]] con los ids del historial.
    Devuelve (ids que no juegan, ids en duda, nombres que no se pudieron distinguir entre dos jugadores).
    'Day-to-day' queda en duda, no fuera. Un nombre sin ningún parecido es alguien sin historial: se ignora."""
    fuera, duda, confusos = set(), set(), []
    for completo, posicion, situacion in bajas:
        ids = [pid for d in (estado.jugadores, estado.porteros) for pid, x in d.items()
               if mismo(_dato(x, "nombre"), completo) and _dato(x, "equipo") == equipo]
        if len(ids) > 1:   # dos con la misma inicial y apellido: probar con la posición
            pos = "D" if posicion == "D" else "F"
            ids = [i for i in ids if i in estado.jugadores and estado.jugadores[i].pos == pos]
            if len(ids) != 1:
                confusos.append(completo)
                continue
        (duda if situacion.lower() == "day-to-day" else fuera).update(ids)
    return fuera, duda, confusos


def _dato(x, clave):
    return x[clave] if isinstance(x, dict) else getattr(x, clave)


def probabilidades(dist, stat, mu, lineas=None):
    """{línea: (probabilidad de más, probabilidad de empate)}."""
    return {l: mas_y_empate(dist[stat], mu, l) for l in (lineas or LINEAS[stat])}


def de_equipo(estado, par, prob, equipo, rival, local, sede, bajas=()):
    """(jugadores del equipo con sus probabilidades, nombres confusos). prob = parametros_probabilidades.json.
    Cada jugador trae p = {mercado activo: (más, empate)} y duda = True si ESPN lo marca día a día."""
    fuera, duda, confusos = ids_fuera(estado, equipo, bajas)
    salida = pr.de_equipo(estado, par, equipo, rival, local, sede, fuera)
    for x in salida:
        x["duda"] = x["id"] in duda
        x["p"] = {nombre(k, l): v for k in pr.STATS for l, v in probabilidades(prob["dist"], k, x[k]).items()
                  if prob["usar"].get(nombre(k, l))}
    return salida, confusos


def de_portero(estado, par, prob, pid, equipo, rival, local):
    """(atajadas proyectadas, {mercado activo: (más, empate)}) del portero que abre."""
    mu = pr.atajadas(estado.portero(pid, equipo, rival, local), par["atajadas"])
    return mu, {nombre("atajadas", l): v for l, v in probabilidades(prob["dist"], "atajadas", mu).items()
                if prob["usar"].get(nombre("atajadas", l))}


# ---------------------------------------------------------------- programa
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
    par = json.loads(ej.PARAMETROS.read_text(encoding="utf-8"))
    conf = (util.leer_json(Path(raiz) / "config.json", {}) or {}).get("nhl") or {}
    hablar("Proyectando cada partido desde 2017 (puede tardar unos minutos)...")
    casos = recoger(dias, par)
    ajustando = "--ajustar" in argv
    if ajustando:
        prob = {"dist": {}, "perdidas": {}}
        for stat, filas in casos.items():
            hablar("Eligiendo distribución de %s..." % stat)
            tipo, perdidas = elegir(pares(filas, PRIMERO), pares(filas, COMPROBAR), LINEAS[stat])
            prob["dist"][stat] = ajustar(tipo, pares(filas, ev.AJUSTE))
            prob["perdidas"][stat] = {t: round(v, 6) for t, v in perdidas.items()}
    else:
        prob = json.loads(PARAMETROS.read_text(encoding="utf-8"))
    hablar("Examinando...")
    limites = conf.get("cal_casos", CAL_CASOS), conf.get("cal_dif", CAL_DIF)
    res = examinar(casos, prob["dist"], ev.EXAMEN, *limites)
    if ajustando:  # regla 6 del plan: lo que no gana a una referencia simple no se activa
        prob["usar"] = {k: ej.gana(f) for k, f in res.items()}
        prob["bandas"] = {k: f["bandas"] for k, f in res.items()}
        PARAMETROS.write_text(json.dumps(prob, separators=(",", ":")) + "\n", encoding="utf-8")
        hablar("Ajustes guardados en " + PARAMETROS.name)

    texto = ["Distribución de cada estadística (pérdida en 2021-22 y 2022-23; menos es mejor):"]
    for stat, d in prob["dist"].items():
        texto.append("  %-12s %-9s %s" % (stat, d["tipo"], "  ".join(
            "%s %.5f" % x for x in prob["perdidas"][stat].items())))
    texto += ["", "Pérdida logarítmica: menos es mejor. Intervalo positivo = Duela gana.",
              informe(res, "Examen 2023-24 a 2025-26", prob["usar"]), "", informe_bandas(res), "",
              informe_anotadores(anotadores(casos, prob["dist"], ev.EXAMEN))]
    nuevos = examinar(casos, prob["dist"], ev.NUEVA, *limites)
    if nuevos:
        texto += ["", informe(nuevos, "Partidos nuevos 2026-27"), "",
                  informe_anotadores(anotadores(casos, prob["dist"], ev.NUEVA))]
    texto += ["", "%d de %d mercados activos." % (sum(prob["usar"].values()), len(prob["usar"])),
              "Líneas fijas de prueba, sin momios: no mide nada contra casas. Todo es práctica."]
    hablar("\n".join(texto))
    return 0


if __name__ == "__main__":
    util.hablar("== NHL: probabilidades de jugador ==")
    sys.exit(principal(sys.argv[1:]))
