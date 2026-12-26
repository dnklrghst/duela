"""NFL picks P2: ¿las proyecciones de jugador le ganan a su promedio reciente? Lo abre Modelo_NFL.cmd.

  python -m sports.nfl.evaluar_jugadores             usa parametros_jugadores.json
  python -m sports.nfl.evaluar_jugadores --ajustar   vuelve a elegirlos con 2017-2022 (tarda varios minutos)

2016 solo sirve de arranque. 2023-2025 no se usa para elegir nada del modelo ni de la referencia.
"""
import json
import random
import sqlite3
import sys
from pathlib import Path

from core import util
from sports.nfl import probabilidad_jugadores as pj
from sports.nfl import proyecciones as pr

PARAMETROS = Path(__file__).with_name("parametros_jugadores.json")
EQUIPO = Path(__file__).with_name("parametros.json")
INFORME = Path(__file__).with_name("INFORME_JUGADORES.md")
DISTRIBUCION = Path(__file__).with_name("distribuciones_jugadores.json")
AJUSTE = tuple(range(2017, 2023))
EXAMEN = (2023, 2024, 2025)
NOMBRES = {"pases_intentos": "Pases intentados", "pases_completos": "Pases completos", "yardas_pase": "Yardas de pase",
           "td_pase": "TD de pase", "intercepciones": "Intercepciones", "acarreos": "Acarreos",
           "yardas_carrera": "Yardas por carrera", "recepciones": "Recepciones",
           "yardas_recepcion": "Yardas por recepción", "yardas_carrera_recepcion": "Carrera + recepción"}
REJILLA = {"vida_parte": (2, 3, 4, 6, 9), "vida_efic": (8, 16, 32), "vida_equipo": (4, 8, 16),
           "temporada": (0.4, 0.6, 0.8, 1.0), "k_parte": (0.3, 0.7, 1.0, 2.0), "k_rec": (20, 40, 80),
           "k_car": (40, 80, 160), "k_qb": (120, 250, 500), "reparto": (0.0, 0.25, 0.5, 0.75, 1.0),
           "rival": (0.0, 0.3, 0.6, 0.9), "propio": (0.4, 0.6, 0.75, 0.9), "permite": (0.0, 0.25, 0.45),
           "marg_car": (0.0, 0.15, 0.3, 0.45), "marg_pase": (0.0, 0.15, 0.3), "k_td": (1, 3, 5, 10, 30),
           "td_base": (-1.0, -0.6, -0.3, 0.0), "td_punto": (0.1, 0.12, 0.14), "td_factor": (0.85, 0.93, 1.0, 1.08)}


def cuenta(mercado, historia):
    """¿Este jugador entra en la prueba de este mercado? Solo se mira su pasado."""
    if len(historia) < 4:
        return False
    h = historia[-8:]
    media = lambda c: sum(x[c] for x in h) / len(h)
    if mercado in ("acarreos", "yardas_carrera"):
        return media("acarreos") >= 5
    if mercado in ("recepciones", "yardas_recepcion"):
        return media("targets") >= 3
    if mercado in ("yardas_carrera_recepcion", "anota"):
        return media("acarreos") >= 5 or media("targets") >= 3
    return media("pases_intentos") >= 10


def casos(salida, mercado):
    """[(partido, proyección, lo que hizo, historia)] de quienes cuentan para el mercado."""
    clave = "td" if mercado == "anota" else mercado
    return [(p, proy[clave], real[mercado], proy["base"]) for p, _, _, proy, real in salida
            if clave in proy and cuenta(mercado, proy["base"])]


def referencia(historia, mercado, n):
    h = historia[-n:]
    if mercado == "anota":  # frecuencia con que anotó, acercada a 25%
        return (sum(x["anota"] > 0 for x in h) + 1.0) / (len(h) + 4)
    return sum(x[mercado] for x in h) / len(h)


def cuadrado(mercado, pred, real):
    """Error al cuadrado; en el anotador, sobre la probabilidad (Brier)."""
    if mercado == "anota":
        return (pr.probabilidad_td(pred)[0] - (real > 0)) ** 2
    return (pred - real) ** 2


def puntaje(salida, referencias):
    """Error del modelo dividido entre el de la referencia, promediado por mercado (menos es mejor)."""
    total = 0.0
    for mercado, ref in referencias.items():
        total += sum(cuadrado(mercado, a, r) for _, a, r, _ in casos(salida, mercado)) / ref
    return total / len(referencias)


def mejores_referencias(salida):
    """{mercado: (partidos previos, error al cuadrado)} elegido con las temporadas de ajuste."""
    elegidas = {}
    for mercado in pr.MERCADOS + ("anota",):
        lista = casos(salida, mercado)
        def error(n):
            if mercado == "anota":
                return sum((referencia(h, mercado, n) - (r > 0)) ** 2 for _, _, r, h in lista)
            return sum((referencia(h, mercado, n) - r) ** 2 for _, _, r, h in lista)
        e, n = min((error(n), n) for n in pr.CUANTOS_PREVIOS)
        elegidas[mercado] = (n, e)
    return elegidas


def ajustar(partidos, filas, equipos, hablar, vueltas=2):
    """Prueba un ajuste a la vez y se queda con lo que baje el error en 2017-2022."""
    cfg = dict(pr.CFG)
    antes = [p for p in partidos if p["season"] <= max(AJUSTE)]
    salida = pr.recorrer(antes, filas, equipos, cfg, AJUSTE)[1]
    refs = {k: v[1] for k, v in mejores_referencias(salida).items()}
    mejor = puntaje(salida, refs)
    for vuelta in range(vueltas):
        cambios = 0
        for nombre, opciones in REJILLA.items():
            for v in opciones:
                if v == cfg[nombre]:
                    continue
                prueba = dict(cfg, **{nombre: v})
                p = puntaje(pr.recorrer(antes, filas, equipos, prueba, AJUSTE)[1], refs)
                if p < mejor - 1e-6:
                    mejor, cfg, cambios = p, prueba, cambios + 1
            hablar("   vuelta %d, %s = %s (error relativo %.4f)" % (vuelta + 1, nombre, cfg[nombre], mejor))
        if not cambios:
            break
    return cfg


def intervalo(dif, repeticiones=2000):
    """dif: {semana: (suma, casos)}. Media e intervalo 95% remuestreando semanas completas."""
    v, azar, muestras = list(dif.values()), random.Random(1), []
    for _ in range(repeticiones):
        s = azar.choices(v, k=len(v))
        muestras.append(sum(x for x, _ in s) / sum(n for _, n in s))
    muestras.sort()
    return (muestras[int(0.025 * repeticiones)], muestras[int(0.975 * repeticiones) - 1])


def medir(salida, mercado, n):
    lista = [c for c in casos(salida, mercado) if c[0]["season"] in EXAMEN]
    dif, am, ar, sesgo = {}, 0.0, 0.0, 0.0
    for p, pred, real, hist in lista:
        ref = referencia(hist, mercado, n)
        if mercado == "anota":
            prob, ocurrio = pr.probabilidad_td(pred)[0], real > 0
            em, er, sesgo = (prob - ocurrio) ** 2, (ref - ocurrio) ** 2, sesgo + prob - ocurrio
            d = em - er
        else:
            em, er, sesgo = abs(pred - real), abs(ref - real), sesgo + pred - real
            d = (pred - real) ** 2 - (ref - real) ** 2
        am, ar = am + em, ar + er
        g = dif.setdefault((p["season"], p["week"]), [0.0, 0])
        g[0] += d
        g[1] += 1
    bajo, alto = intervalo(dif)
    total = len(lista)
    return {"n": total, "modelo": am / total, "referencia": ar / total, "sesgo": sesgo / total,
            "gana": "modelo" if alto < 0 else "referencia" if bajo > 0 else "empate"}


def informe(resultados):
    t = ["# NFL picks P2: proyecciones de jugador", "",
         "Elegido con 2017-2022; examen 2023-2025. Referencia: el promedio reciente del propio jugador.",
         "Se supone que se sabe quién estará disponible y quién es el QB titular. No se usan líneas de casas.",
         "Que gane al promedio no significa que gane a una casa.", "",
         "| Mercado | Casos | Falla el modelo | Falla el promedio | Sesgo | ¿Quién gana? |", "|---|---|---|---|---|---|"]
    lectura = {"modelo": "**modelo**", "referencia": "promedio", "empate": "sin diferencia clara"}
    for mercado, r in resultados.items():
        if mercado == "anota":
            t.append("| Anota TD (Brier) | %d | %.4f | %.4f | %+.1f puntos | %s |" %
                     (r["n"], r["modelo"], r["referencia"], 100 * r["sesgo"], lectura[r["gana"]]))
        else:
            t.append("| %s | %d | %.2f | %.2f | %+.2f | %s |" % (NOMBRES[mercado], r["n"], r["modelo"],
                                                               r["referencia"], r["sesgo"], lectura[r["gana"]]))
    t += ["", "- «Falla» = error medio en las unidades del mercado; en TD, error de la probabilidad (menos es mejor).",
          "- Quién gana se decide con el error al cuadrado y un intervalo del 95% por semanas.",
          "- Donde no gana el modelo, se usará el promedio y se dirá.",
          "- Sesgo positivo: el modelo proyecta de más."]
    return "\n".join(t) + "\n"


def probabilidades(salida, ajustando):
    """P3: ajusta las distribuciones con 2017-2022 (solo al ajustar) y revisa la calibración en 2023-2025."""
    de = lambda temporadas: {k: [(pred, real, hist) for p, pred, real, hist in casos(salida, k)
                                 if p["season"] in temporadas] for k in pr.MERCADOS + ("anota",)}
    if ajustando or not DISTRIBUCION.exists():
        dist = pj.ajustar({k: [(a, b) for a, b, _ in v] for k, v in de(AJUSTE).items()})
        DISTRIBUCION.write_text(json.dumps(dist, separators=(",", ":")) + "\n", encoding="utf-8")
    else:
        dist = json.loads(DISTRIBUCION.read_text(encoding="utf-8"))
    return pj.calibrar(dist, de(EXAMEN))


def informe_calibracion(cal):
    nombres = dict(NOMBRES, anota_1="Anota TD", anota_2="Anota 2+ TD")
    t = ["", "## ¿Sale lo que dice? (2023-2025)", "",
         "Cada casilla: lo que Duela dijo en promedio → lo que pasó (casos). ✓ = diferencia menor a 3 puntos con",
         "200 casos o más. Las líneas de prueba salen de la mediana reciente del jugador, no de una casa.", "",
         "| Mercado | " + " | ".join("%d-%d%%" % (b, b + 9) for b in (50, 60, 70, 80, 90)) + " |",
         "|---" * 6 + "|"]
    celda = lambda c: "—" if not c else "%.0f→%.0f%s (%d)" % (100 * c["dicho"], 100 * c["real"],
                                                            " ✓" if c["calibrado"] else "", c["casos"])
    for k, bandas in cal.items():
        if not k.startswith("anota"):
            t.append("| %s | %s |" % (nombres[k], " | ".join(celda(bandas.get(str(b))) for b in (50, 60, 70, 80, 90))))
    for k in ("anota_1", "anota_2"):
        t += ["", "**%s:** " % nombres[k] + "; ".join(celda(c) for c in cal[k].values())]
    t += ["", "Lo que no tiene ✓ se mostrará como «sin calibrar»."]
    return "\n".join(t) + "\n"


def principal(raiz=util.RAIZ, hablar=util.hablar, args=()):
    try:
        partidos, filas = pr.cargar_datos(raiz)
        hablar("Pronóstico de equipo semana por semana...")
        equipos = pr.pronostico_equipos(raiz, partidos, json.loads(EQUIPO.read_text(encoding="utf-8")))
    except (FileNotFoundError, sqlite3.OperationalError) as e:
        hablar(str(e))
        return 1
    guardado = json.loads(PARAMETROS.read_text(encoding="utf-8")) if PARAMETROS.exists() else None
    ajustando = "--ajustar" in args or not guardado
    cfg = ajustar(partidos, filas, equipos, hablar) if ajustando else guardado["cfg"]
    hablar("Examinando 2023-2025...")
    salida = pr.recorrer(partidos, filas, equipos, cfg, AJUSTE + EXAMEN)[1]
    previos = {k: v[0] for k, v in mejores_referencias(
        [x for x in salida if x[0]["season"] in AJUSTE]).items()} if ajustando else guardado["previos"]
    resultados = {k: medir(salida, k, previos[k]) for k in pr.MERCADOS + ("anota",)}
    cal = probabilidades(salida, ajustando)
    texto = informe(resultados) + informe_calibracion(cal)
    PARAMETROS.write_text(json.dumps({"cfg": cfg, "previos": previos, "usar": {
        k: "modelo" if r["gana"] == "modelo" else "promedio" for k, r in resultados.items()},
        "calibrado": {k: [b for b, c in v.items() if c["calibrado"]] for k, v in cal.items()}},
        ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    INFORME.write_text(texto, encoding="utf-8")
    hablar("")
    hablar(texto)
    hablar("Guardado en sports/nfl/INFORME_JUGADORES.md")
    return 0


if __name__ == "__main__":
    sys.exit(principal(args=sys.argv[1:]))
