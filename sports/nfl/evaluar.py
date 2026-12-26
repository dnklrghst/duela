"""NFL fase 3: examen del modelo contra las referencias. Lo abre Modelo_NFL.cmd.

  python -m sports.nfl.evaluar             examina con los ajustes guardados en parametros.json
  python -m sports.nfl.evaluar --ajustar   vuelve a elegir los ajustes (SOLO con 2016-2022) y los guarda
"""
import itertools
import json
import random
import sys
from pathlib import Path

from core import util
from sports.nfl import ajustes, historial, modelo as m, probabilidades

AJUSTE = range(2016, 2023)
EXAMEN = range(2023, 2026)
PARAMETROS = Path(__file__).with_name("parametros.json")

REJILLA = {"olvido": (0.92, 0.95, 0.975, 1.0), "arrastre": (0.2, 0.35, 0.5, 0.7),
           "penal_of": (60, 150, 300), "mult_def": (1.0, 2.0, 4.0), "limite_wp": (0.0, 0.05, 0.1)}
REJILLA_ELO = {"k": (14, 20, 26, 32), "arrastre": (0.4, 0.55, 0.67, 0.8), "casa": (25, 40, 48, 60)}


def combinaciones(rejilla):
    return [dict(zip(rejilla, v)) for v in itertools.product(*rejilla.values())]


def media(x):
    return sum(x) / len(x)


def margen(p):
    return p["home_score"] - p["away_score"]


def total(p):
    return p["home_score"] + p["away_score"]


def de(partidos, temporadas):
    return [p for p in partidos if p["season"] in temporadas and m.jugado(p)]


def ajustar(partidos, db, hablar):
    """Elige todo mirando únicamente las temporadas de AJUSTE."""
    base = de(partidos, AJUSTE)
    hablar("Ajustando Elo...")
    mejor_elo = min(combinaciones(REJILLA_ELO),
                    key=lambda c: (lambda e: media([abs(margen(p) - e[p["game_id"]]) for p in base]))(m.elo(partidos, c)))
    hablar("Ajustando el modelo (432 combinaciones, tarda varios minutos)...")
    jugadas = {w: m.cargar_jugadas(db, w) for w in REJILLA["limite_wp"]}
    mejor = None
    for i, conf in enumerate(combinaciones(REJILLA), 1):
        car = m.caracteristicas([p for p in partidos if p["season"] <= AJUSTE[-1]], jugadas[conf["limite_wp"]], conf)
        coef = m.ajustar_coef(partidos, car, AJUSTE)
        err = media([abs(margen(p) - m.proyectar(car[p["game_id"]], coef)[0]) for p in base])
        if mejor is None or err < mejor[0]:
            mejor = (err, conf, coef)
        if i % 72 == 0:
            hablar("   %d de 432; mejor error hasta ahora %.3f" % (i, mejor[0]))
    # Mezcla con Elo: el peso también se elige solo en AJUSTE
    car = m.caracteristicas(partidos, jugadas[mejor[1]["limite_wp"]], mejor[1])
    e = m.elo(partidos, mejor_elo)
    peso = min((i / 20 for i in range(21)), key=lambda w: media(
        [abs(margen(p) - (w * m.proyectar(car[p["game_id"]], mejor[2])[0] + (1 - w) * e[p["game_id"]]))
         for p in base]))
    hablar("Ajustando quarterback y lesiones...")
    bajas = ajustes.ajustar(partidos, ajustes.datos(db), e, AJUSTE, hablar)
    par = {"modelo": mejor[1], "coef": mejor[2], "elo": mejor_elo, "peso_modelo": peso, "bajas": bajas}
    hablar("Ajustando probabilidades...")
    par["prob"] = probabilidades.ajustar(db, par)
    return par


def intervalo(partidos, diferencias, veces=4000):
    """IC 90% de la mejora, remuestreando semanas completas."""
    bloques = {}
    for p, d in zip(partidos, diferencias):
        bloques.setdefault((p["season"], p["week"]), []).append(d)
    bloques = [(sum(b), len(b)) for b in bloques.values()]
    azar = random.Random(7)
    medias = []
    for _ in range(veces):
        muestra = azar.choices(bloques, k=len(bloques))
        medias.append(sum(s for s, _ in muestra) / sum(n for _, n in muestra))
    medias.sort()
    return medias[int(veces * 0.05)], medias[int(veces * 0.95) - 1]


def examinar(partidos, db, par):
    car = m.caracteristicas(partidos, m.cargar_jugadas(db, par["modelo"]["limite_wp"]), par["modelo"])
    e = m.elo(partidos, par["elo"])
    g = [p for p in de(partidos, EXAMEN) if p["spread_line"] is not None and p["total_line"] is not None]
    w = par["peso_modelo"]
    pm = {p["game_id"]: m.proyectar(car[p["game_id"]], par["coef"]) for p in g}
    margenes = {
        "Local por N": [car[p["game_id"]]["localia"] for p in g],
        "Elo": [e[p["game_id"]] for p in g],
        "Modelo EPA": [pm[p["game_id"]][0] for p in g],
        "Mezcla EPA+Elo": [w * pm[p["game_id"]][0] + (1 - w) * e[p["game_id"]] for p in g],
        "Linea de cierre": [p["spread_line"] for p in g],
    }
    v = ajustes.variables(partidos, ajustes.datos(db), par["bajas"]["conf"])
    margenes["Elo + QB y bajas"] = [ajustes.margen(e[p["game_id"]], v[p["game_id"]], par["bajas"]["coef"]) for p in g]
    totales = {
        "Promedio de liga": [car[p["game_id"]]["promedio"] for p in g],
        "Modelo EPA": [pm[p["game_id"]][1] for p in g],
        "Linea de cierre": [p["total_line"] for p in g],
    }
    res = {"partidos": len(g), "margen": {}, "total": {}}
    for clave, tabla, real, base in (("margen", margenes, margen, "Elo"), ("total", totales, total, "Promedio de liga")):
        errores = {n: [abs(real(p) - x) for p, x in zip(g, v)] for n, v in tabla.items()}
        for nombre, err in errores.items():
            fila = {"error": media(err), "contra": base}
            if nombre != base:
                fila["mejora"] = media(errores[base]) - media(err)
                fila["ic90"] = intervalo(g, [a - b for a, b in zip(errores[base], err)])
            if clave == "margen":
                pares = [(x > 0) == (margen(p) > 0) for p, x in zip(g, tabla[nombre]) if margen(p) != 0 and x != 0]
                fila["acierto"] = 100 * sum(pares) / len(pares) if pares else 0.0
            res[clave][nombre] = fila
    return res


def decidir(res):
    """Regla fijada antes de mirar el examen: reemplaza al Elo solo si TODO el intervalo de la mejora es positivo.
    Entre los que lo logren, el de menor error."""
    ganan = [(f["error"], n) for n, f in res["margen"].items()
             if n in ("Modelo EPA", "Mezcla EPA+Elo", "Elo + QB y bajas") and f["ic90"][0] > 0]
    return min(ganan)[1] if ganan else "Elo"


def informe(res):
    lineas = ["Examen 2023-2025: %d partidos. Error = puntos de diferencia en promedio (menos es mejor)."
              % res["partidos"]]
    for clave, titulo in (("margen", "MARGEN"), ("total", "TOTAL DE PUNTOS")):
        lineas += ["", titulo]
        for n, f in res[clave].items():
            t = "  %-18s error %6.2f" % (n, f["error"])
            if "acierto" in f:
                t += "   ganador %4.1f%%" % f["acierto"]
            if "mejora" in f:
                t += "   mejora vs %s %+.2f (entre %+.2f y %+.2f)" % (f["contra"], f["mejora"], *f["ic90"])
            lineas.append(t)
    lineas += ["", "Para el margen se usa: " + decidir(res)]
    f = res["total"]["Modelo EPA"]
    lineas.append("Para el total se usa: " + ("Modelo EPA" if f["ic90"][0] > 0 else "Promedio de liga"))
    lineas.append("El examen de QB usa al titular que sí inició. No hay ninguna ventaja demostrada contra las casas.")
    return "\n".join(lineas)


def principal(argv, raiz=util.RAIZ, hablar=util.hablar):
    db = historial.abrir(raiz)
    try:
        partidos = m.cargar_partidos(db)
        hay = {s for s, in db.execute("SELECT DISTINCT season FROM jugadas")}
        faltan = [a for a in range(m.DESDE, EXAMEN[-1] + 1) if a not in hay]
        info = ajustes.datos(db)
        if not partidos or faltan or not info[1] or not info[2]:
            hablar("Falta el historial. Corre primero Cargar_NFL.cmd.")
            return 1
        if "--ajustar" in argv:
            par = ajustar(partidos, db, hablar)
            PARAMETROS.write_text(json.dumps(par, indent=1) + "\n", encoding="utf-8")
            hablar("Ajustes guardados en " + PARAMETROS.name)
        else:
            par = json.loads(PARAMETROS.read_text(encoding="utf-8"))
        hablar(informe(examinar(partidos, db, par)))
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    util.hablar("== NFL: modelo de equipo contra referencias ==")
    sys.exit(principal(sys.argv[1:]))
