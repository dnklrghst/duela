"""¿Ayudan de verdad los argumentos de las recomendaciones? Se prueba avanzando por fecha, solo con lo anterior.

No cambia nada de Duela: solo escribe datos/resultado_argumentos.txt.

Jugadores: se compara cuánto acertaron contra lo que Duela decía, con el argumento a favor y en contra.
Equipos: no hay líneas viejas guardadas, así que se compara contra la proyección de Duela. Un argumento que ni
así suma nada es adorno; uno que ayuda es prometedor, pero no está probado contra la línea de la casa."""
import sys
from bisect import bisect_left
from datetime import date
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util  # noqa: E402
from herramientas import calibrar_picks  # noqa: E402
from sports.nba import datos, equipos, picks  # noqa: E402
from sports.nba import modelo as m  # noqa: E402
from sports.nba.proyeccion import PARAMETROS  # noqa: E402

MINIMO = 200  # con menos casos no se opina


def intervalo(casos, repeticiones=2000):
    """casos: [(dia, valor)]. Rango del 95% de la media, remuestreando días completos."""
    dias = {}
    for d, v in casos:
        s = dias.setdefault(d, [0.0, 0])
        s[0] += v
        s[1] += 1
    a = np.array(list(dias.values()))
    i = np.random.default_rng(1).integers(0, len(a), (repeticiones, len(a)))
    medias = a[i, 0].sum(1) / a[i, 1].sum(1)
    return float(np.percentile(medias, 2.5)), float(np.percentile(medias, 97.5))


def diferencia(favor, contra, repeticiones=2000):
    """favor y contra: [(dia, acierto - probabilidad)]. (diferencia, bajo, alto) de favor menos contra."""
    dias = {}
    for lado, casos in enumerate((favor, contra)):
        for d, v in casos:
            s = dias.setdefault(d, [0.0, 0, 0.0, 0])
            s[2 * lado] += v
            s[2 * lado + 1] += 1
    a = np.array(list(dias.values()))
    i = np.random.default_rng(1).integers(0, len(a), (repeticiones, len(a)))
    t = a[i].sum(1)
    t = t[(t[:, 1] > 0) & (t[:, 3] > 0)]
    difs = t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3]
    media = np.mean([v for _, v in favor]) - np.mean([v for _, v in contra])
    return float(media), float(np.percentile(difs, 2.5)), float(np.percentile(difs, 97.5))


def veredicto(casos, bajo, mitades, neutro):
    """mitades: el valor en la primera y la segunda mitad de las fechas."""
    if casos < MINIMO:
        return "POCOS CASOS"
    if bajo > neutro and all(x > neutro for x in mitades):
        return "AYUDA"
    if all(x <= neutro for x in mitades):
        return "NO SUMA"
    return "NO SE SABE"


GRUPO_PARTIDOS = 25  # partidos del rival que cuentan para lo que permite a una posición
CAMBIO_POS = 0.05     # menos de 5% contra la liga no es argumento


def por_posicion(hist, posiciones):
    """función(rival, id, mercado, dia) -> % (como fracción) que ese rival permite a la posición del jugador frente
    a la liga, usando solo partidos anteriores. None si no se sabe la posición o hay poca muestra."""
    crudo = {}
    for j, filas in hist.items():
        g = posiciones.get(j)
        if not g:
            continue
        for f in filas:
            x = crudo.setdefault((f["rival"], g), {}).setdefault(f["dia"], np.zeros(6))
            x += [f["pts"], f["reb"], f["ast"], f["tri"], f["min"], 1]
    series, liga = {}, {}
    for (rival, g), dias in crudo.items():
        orden = sorted(dias)
        series[rival, g] = (orden, np.cumsum([dias[d] for d in orden], axis=0))
        for d in orden:
            liga.setdefault(g, {}).setdefault(d, np.zeros(6))
            liga[g][d] = liga[g][d] + dias[d]
    for g, dias in liga.items():
        orden = sorted(dias)
        liga[g] = (orden, np.cumsum([dias[d] for d in orden], axis=0))
    columnas = {"pts": 0, "reb": 1, "ast": 2, "tri": 3}

    def ultimos(serie, dia, cuantos):
        orden, suma = serie
        i = bisect_left(orden, dia)
        if i < 10:
            return None
        return suma[i - 1] - (suma[i - 1 - cuantos] if i > cuantos else 0)

    def factor(rival, j, mercado, dia):
        g = posiciones.get(j)
        if not g or (rival, g) not in series:
            return None
        a = ultimos(series[rival, g], dia, GRUPO_PARTIDOS)
        b = ultimos(liga[g], dia, GRUPO_PARTIDOS * 15)
        if a is None or b is None or not a[4] or not b[4]:
            return None
        cols = [columnas[s] for s in picks.MERCADOS[mercado]]
        base = sum(b[i] for i in cols) / b[4]
        return float(sum(a[i] for i in cols) / a[4] / base - 1) if base else None

    return factor


def argumentos_jugador(cfg, margen, c, posicion=None):
    """{argumento: True a favor, False en contra}; los que no aplican no salen."""
    sale, cd, previas, mas = {}, c["cd"], c["previas"], c["cd"]["lado"] == "más"
    k, n, contradice = picks.con_historial(c["antes"], cd["linea"], cd["lado"], cd["p"], cfg)
    if n >= 8:
        sale["Historial reciente"] = k / n >= cd["p"] - 0.03
        sale["Historial coincide con la probabilidad"] = not contradice
    fr = c["rivales"]
    partes = picks.MERCADOS[c["mercado"]]
    rival = round(100 * (sum(fr.get(s, 1.0) for s in partes) / len(partes) - 1))
    if abs(rival) >= 3:
        sale["Lo que permite el rival"] = (rival > 0) == mas
    pos = posicion(c["rival"], c["j"], c["mercado"], c["dia"]) if posicion else None
    if pos is not None and abs(pos) >= CAMBIO_POS:
        sale["Lo que permite el rival a su posición"] = (pos > 0) == mas
    if c["extra"] >= cfg["causa_min"]:
        sale["Bajas en su equipo"] = mas
    minutos = float(c["minutos"].mean())
    necesita = (int(cd["linea"]) + 1) / max(float(c["sim"].mean()) / minutos, 1e-9)
    sale["Minutos proyectados contra la línea"] = (minutos >= round(necesita)) == mas
    if mas and minutos >= 30:
        sale["Sin riesgo de paliza"] = abs(margen) < 13
    q = picks.calidad(len(previas), float(np.mean([f["min"] for f in previas[-10:]])),
                      float(np.std([f["min"] for f in previas[-15:]])))[0]
    sale["Minutos estables y muestra amplia"] = q == "A"
    return sale


def jugadores(hist, cfg, marcadores, posicion=None, triples=None):
    casos = []

    def ver(**c):
        cd = c["cd"]
        if triples is not None and c["mercado"] == "tri" and cd["p"] >= 0.55:
            triples.append((c["dia"], c["gano"], cd["p"], cd["lado"]))
        if cd["p"] < cfg["oportunidad_min"] or cd["p"] > cfg["alta_max"]:
            return
        propios = marcadores.get((c["dia"], c["eq"]))
        rival = marcadores.get((c["dia"], c["rival"]))
        margen = propios - rival if propios is not None and rival is not None else 0.0
        casos.append((c["dia"], c["gano"], cd["p"], argumentos_jugador(cfg, margen, c, posicion)))

    calibrar_picks.medir(hist, cfg, desde=0.4, objetivo=marcadores, ver=ver)
    return casos


def reporte_jugadores(casos, alta_min):
    if not casos:
        return ["No hay tiros por jugador. Ejecuta primero Cargar_historial.cmd."]
    medio = sorted(c[0] for c in casos)[len(casos) // 2]
    sale = ["JUGADORES (%d picks simulados, con líneas estimadas)" % len(casos),
            "Cifra: cuántos puntos de acierto sobre lo esperado separa al argumento a favor del de en contra."]
    for nombre in sorted({k for c in casos for k in c[3]}):
        lados = {v: [(d, g - p) for d, g, p, a in casos if a.get(nombre) is v] for v in (True, False)}
        n = min(len(lados[True]), len(lados[False]))
        if not n:
            sale.append("  %-42s POCOS CASOS (solo aparece de un lado)" % nombre)
            continue
        dif, bajo, alto = diferencia(lados[True], lados[False])
        mitades = []
        for antes in (True, False):
            a, b = ([v for d, v in lados[x] if (d < medio) is antes] for x in (True, False))
            mitades.append(float(np.mean(a) - np.mean(b)) if a and b else 0.0)
        sale.append("  %-42s %-11s %+5.1f (de %+.1f a %+.1f) | mitades %+.1f y %+.1f | casos %d y %d" % (
            nombre, veredicto(n, bajo, mitades, 0), 100 * dif, 100 * bajo, 100 * alto,
            100 * mitades[0], 100 * mitades[1], len(lados[True]), len(lados[False])))
    altas = [(g, p) for _, g, p, _ in casos if p >= alta_min]
    if altas:
        sale.append("  Alta probabilidad: Duela decía %.1f%% y pasó %.1f%% (%d casos)." % (
            100 * np.mean([p for _, p in altas]), 100 * np.mean([g for g, _ in altas]), len(altas)))
    return sale


def reporte_triples(casos):
    """¿En triples Duela promete más de lo que pasa? Por lado y por rango de probabilidad."""
    sale = ["TRIPLES (dijo / pasó). BAJAR = pasó al menos 3 puntos menos con suficientes casos."]
    for lado in ("más", "menos"):
        for bajo, alto in ((0.55, 0.65), (0.65, 0.75), (0.75, 0.85), (0.85, 1.01)):
            x = [(g, p) for _, g, p, l in casos if l == lado and bajo <= p < alto]
            if not x:
                continue
            dicho, paso = 100 * np.mean([p for _, p in x]), 100 * np.mean([g for g, _ in x])
            estado = "POCOS CASOS" if len(x) < MINIMO else "BAJAR" if dicho - paso >= 3 else "BIEN"
            sale.append("  %-6s %2.0f a %3.0f%%   dijo %.1f%%  pasó %.1f%%  casos %d  %s" % (
                lado, 100 * bajo, min(100, 100 * alto), dicho, paso, len(x), estado))
    return sale


def argumentos_equipo(tabla, local, visita, descanso):
    """[(mercado, argumento, signo)] con las mismas reglas que sports/nba/recomendar.py."""
    lugar = lambda e, d: ((tabla.get(e) or {}).get("lugar") or {}).get(d)  # noqa: E731
    sale = []
    for dato, nombre in (("ritmo", "Ritmo de los dos"), ("defensa", "Defensas de los dos")):
        a, b = lugar(local, dato), lugar(visita, dato)
        if not a or not b:
            continue
        arriba, abajo = a <= 10 and b <= 10, a >= 21 and b >= 21
        sube, baja = (arriba, abajo) if dato == "ritmo" else (abajo, arriba)
        if sube or baja:
            sale.append(("total", nombre, 1 if sube else -1))
    if descanso[local] != descanso[visita]:
        sale.append(("margen", "Noches seguidas (spread)", -1 if descanso[local] else 1))
    neto = {}
    for e in (local, visita):
        x = tabla.get(e) or {}
        if x.get("ataque") is not None and x.get("defensa") is not None:
            neto[e] = x["ataque"] - x["defensa"]
    if len(neto) == 2 and abs(neto[local] - neto[visita]) >= 4:
        sale.append(("margen", "Mejor equipo en la temporada", 1 if neto[local] > neto[visita] else -1))
    for mercado, eq, rival in (("local", local, visita), ("visita", visita, local)):
        for equipo, dato, nombre in ((rival, "defensa", "Defensa del rival"), (eq, "ataque", "Ataque propio")):
            n = lugar(equipo, dato)
            if not n:
                continue
            bueno, malo = (n >= 21, n <= 10) if dato == "defensa" else (n <= 10, n >= 21)
            if bueno or malo:
                sale.append((mercado, nombre + " (puntos de equipo)", 1 if bueno else -1))
        if descanso[eq]:
            sale.append((mercado, "Noches seguidas (puntos de equipo)", -1))
    return sale


def filas_equipo(db):
    juegos = m.cargar(db)
    if not juegos:
        return []
    return m.recorrer(juegos, PARAMETROS["modelo"], min(j["temp"] for j in juegos) + 1)


def reporte_equipos(db, filas):
    if not filas:
        return ["No hay partidos suficientes. Ejecuta primero Cargar_historial.cmd."]
    reales = []
    for f in filas:
        margen, total = m.predecir(f, PARAMETROS["mezcla"])
        pl, pv = (f["total"] + f["margen"]) / 2, (f["total"] - f["margen"]) / 2
        reales.append({"total": f["total"] - total, "margen": f["margen"] - margen,
                       "local": pl - (total + margen) / 2, "visita": pv - (total - margen) / 2})
    medio = filas[len(filas) // 2]["dia"]
    # se quita el sesgo general de cada mitad: si no, "más" saldría premiado solo por eso
    sesgo = {(a, k): float(np.median([r[k] for f, r in zip(filas, reales) if (f["dia"] < medio) is a] or [0]))
             for a in (True, False) for k in reales[0]}
    tablas, casos = {}, {}
    for f, r in zip(filas, reales):
        dia = f["dia"]
        if dia not in tablas:
            tablas[dia] = equipos.estadisticas(db, f["temp"], dia)
        tabla = tablas[dia]
        if any((tabla.get(e) or {}).get("partidos", 0) < 10 for e in (f["local"], f["visita"])):
            continue
        descanso = {f["local"]: bool(f["bl"]), f["visita"]: bool(f["bv"])}
        for mercado, nombre, signo in argumentos_equipo(tabla, f["local"], f["visita"], descanso):
            resto = r[mercado] - sesgo[(dia < medio, mercado)]
            if resto:
                casos.setdefault(nombre, []).append((dia, float(resto * signo > 0)))
    sale = ["EQUIPOS (contra la proyección de Duela, no contra la casa)",
            "Cifra: % de veces que el resultado se fue hacia donde decía el argumento. 50% es no saber nada; menos de 50% suele ser que Duela ya lo cuenta, o de más."]
    for nombre, c in sorted(casos.items()):
        bajo, alto = intervalo(c)
        mitades = [float(np.mean([v for d, v in c if (d < medio) is a] or [0.5])) for a in (True, False)]
        sale.append("  %-42s %-11s %.1f%% (de %.1f a %.1f) | mitades %.1f y %.1f | casos %d" % (
            nombre, veredicto(len(c), bajo, mitades, 0.5), 100 * np.mean([v for _, v in c]), 100 * bajo,
            100 * alto, 100 * mitades[0], 100 * mitades[1], len(c)))
    return sale


def main():
    cfg = dict(picks.CFG, **(util.cargar_config(RAIZ).get("picks") or {}))
    cfg["simulaciones"] = 2000
    db = datos.abrir(RAIZ)
    print("Calculando... puede tardar bastante y la pantalla quedarse quieta. No la cierres.", flush=True)
    filas = filas_equipo(db)
    sale = ["Prueba de argumentos, " + date.today().isoformat(), ""] + reporte_equipos(db, filas) + [""]
    print("Equipos listos. Faltan los jugadores (es lo más tardado).", flush=True)
    hist = picks.historial(db, datos.hoy_nba(util.ahora_utc()))
    posiciones = dict(db.execute("SELECT id,posicion FROM plantillas"))
    triples = []
    casos = jugadores(hist, cfg, calibrar_picks.marcadores(db), por_posicion(hist, posiciones), triples) if hist else []
    sale += reporte_jugadores(casos, cfg["alta_min"])
    sale += [""] + reporte_triples(triples)
    sale.append("La posición es la de las plantillas de hoy.")
    sale += ["", "No se probaron: la proyección contra la línea, las bajas en total y spread, y «falta confirmar quién juega»."]
    texto = "\n".join(sale)
    ruta = RAIZ / "datos" / "resultado_argumentos.txt"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    print("\n" + texto + "\n\nGuardado en datos\\resultado_argumentos.txt. Manda ese archivo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
