"""Soccer S7: de la proyección de un jugador a la probabilidad de pasar una línea. Solo biblioteca estándar.

  python -m sports.soccer.probabilidad_jugadores             examina con parametros_probabilidades_jugadores.json
  python -m sports.soccer.probabilidad_jugadores --ajustar   vuelve a elegir (solo con partidos antes de CORTE)

Para cada dato se prueban tres formas (Poisson, binomial negativa y empírica, las mismas de NHL). Se elige la que
mejor explica oct 2026 ajustada con lo anterior, y luego se ajusta con todo lo anterior a CORTE. El examen usa los
partidos desde CORTE contra tres referencias simples: en qué parte de sus últimos 5 partidos pasó la línea, en qué
parte de todos los suyos y en qué parte lo hacen los de su posición. Un mercado se activa solo si le gana a las tres.
Aun activo, un porcentaje solo se da si su banda cumple la calibración; si no, es "sin calibrar".
Se hace dos veces: sin saber quién es titular ("sin") y sabiéndolo ("con").
Todo supone que el jugador SÍ juega. Las líneas son fijas de prueba: NO son de nadie y no hay momios.
"""
import json
import sys
from pathlib import Path

from core import util
from sports.nhl import probabilidad_jugadores as formas
from sports.soccer import evaluar as g, historial, jugadores as j

PARAMETROS = Path(__file__).with_name("parametros_probabilidades_jugadores.json")
ELEGIR = "2026-10-01"   # la forma se elige ajustando antes de este día y comprobando hasta CORTE
MIN_PJ = 8              # partidos previos del jugador para darle un porcentaje
MODOS = ("sin", "con")  # sin o con alineación confirmada
NUEVOS = ("gol_asis", "recibidas", "tarjeta")   # S6 no los proyecta
STATS = j.STATS + NUEVOS
LINEAS = {"goles": (0.5, 1.5), "asistencias": (0.5,), "gol_asis": (0.5,), "tiros": (0.5, 1.5, 2.5, 3.5),
          "puerta": (0.5, 1.5), "faltas": (0.5, 1.5, 2.5), "recibidas": (0.5, 1.5, 2.5), "tarjeta": (0.5,),
          "atajadas": (1.5, 2.5, 3.5, 4.5)}
CORTES = (0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.0)   # bandas de "más de"
CAL_CASOS, CAL_DIF, CAL_REL = 200, 0.03, 0.2   # config.json, apartado "soccer"


def nombre(stat, linea):
    return "%s %s" % (stat, linea)


def completar(filas):
    """Agrega los datos que salen de otros. Cada amarilla o roja cuenta 1, como en las tarjetas de equipo."""
    for f in filas:
        f["gol_asis"] = (f.get("goles") or 0) + (f.get("asistencias") or 0)
        f["tarjeta"] = (f.get("amarillas") or 0) + (f.get("rojas") or 0)
        f["recibidas"] = f.get("recibidas") or 0
    return filas


def libro_de(db, liga, fecha):
    libro = j.Libro(STATS)
    for dia in j.m_por_fecha(completar([f for f in j.cargar_filas(db) if f["liga"] == liga and f["fecha"] < fecha])):
        libro.agregar(dia)
    return libro


# ---------------------------------------------------------------- los casos
def recoger(filas, proy, desde_refs=j.CORTE):
    """{stat: [caso]} recorriendo en orden: cada fecha usa solo lo anterior. proy = {stat: {peso,k,rival}}.
    Las referencias solo se calculan desde 'desde_refs' (examen)."""
    libro = j.Libro(STATS)
    posicion = {}   # (liga, grupo, stat, línea) -> [veces que pasó, apariciones]
    casos = {s: [] for s in proy}
    for dia in j.m_por_fecha(completar(filas)):
        for f in dia:
            x = libro.jugadores.get((f["liga"], f["player_id"]))
            if not x or len(x["partidos"]) < j.PREVIOS:
                continue
            rival = f["visita"] if f["equipo"] == f["local"] else f["local"]
            for s, p in proy.items():
                if not j.aplica(s, x):
                    continue
                base = libro.base(f["liga"], x, s, p["peso"], rival, f["equipo"] == f["local"])
                caso = {"liga": f["liga"], "fecha": f["fecha"], "pj": len(x["partidos"]), "real": int(f[s] or 0)}
                for modo, titular in (("sin", None), ("con", bool(f["titular"]))):
                    caso[modo] = j.esperado(base, libro.minutos(x, p["peso"], titular), p["k"], p["rival"])
                if f["fecha"] >= desde_refs:
                    suyos = [y[s] or 0 for y in x["partidos"]]
                    caso["refs"] = {}
                    for l in LINEAS[s]:   # suavizadas: nunca dicen 0% ni 100%
                        v, n = posicion.get((f["liga"], x["grupo"] or "MED", s, l), (0, 0))
                        caso["refs"][l] = tuple((sum(y > l for y in c) + 0.5) / (len(c) + 1)
                                                for c in (suyos[-j.RECIENTES:], suyos)) + ((v + 0.5) / (n + 1),)
                casos[s].append(caso)
        libro.agregar(dia)
        for f in dia:
            grupo = libro.jugadores[(f["liga"], f["player_id"])]["grupo"] or "MED"
            for s in proy:
                if (grupo == "POR") != (s == "atajadas"):
                    continue
                for l in LINEAS[s]:
                    t = posicion.setdefault((f["liga"], grupo, s, l), [0, 0])
                    t[0] += (f[s] or 0) > l
                    t[1] += 1
    return casos


def proyecciones_nuevas(filas):
    """Elige peso, k y rival de los datos que S6 no tiene, solo con partidos antes de CORTE."""
    libro, salida = j.Libro(STATS), {s: {p: [] for p in j.REJILLA_PESO} for s in NUEVOS}
    for dia in j.m_por_fecha(completar([f for f in filas if f["fecha"] < j.CORTE])):
        for f in dia:
            x = libro.jugadores.get((f["liga"], f["player_id"]))
            if not x or len(x["partidos"]) < j.PREVIOS:
                continue
            rival = f["visita"] if f["equipo"] == f["local"] else f["local"]
            for peso in j.REJILLA_PESO:
                minutos = libro.minutos(x, peso)
                for s in NUEVOS:
                    if j.aplica(s, x):
                        salida[s][peso].append({"fecha": f["fecha"], "real": f[s] or 0, "min": minutos,
                                                "base": libro.base(f["liga"], x, s, peso, rival,
                                                                   f["equipo"] == f["local"])})
        libro.agregar(dia)
    return {s: j.ajustar(salida[s]) for s in NUEVOS}


def ajustar_formas(casos):
    """(dist {modo: {stat: forma}}, pérdidas al elegir). Solo mira partidos antes de CORTE."""
    dist, perdidas = {m: {} for m in MODOS}, {}
    for s, filas in casos.items():
        viejos = [c for c in filas if c["fecha"] < j.CORTE]
        primero = [(c["sin"], c["real"]) for c in viejos if c["fecha"] < ELEGIR]
        comprobar = [(c["sin"], c["real"]) for c in viejos if c["fecha"] >= ELEGIR]
        if len(primero) < j.MIN_EXAMEN or len(comprobar) < j.MIN_EXAMEN:
            continue
        tipo, por_tipo = formas.elegir(primero, comprobar, LINEAS[s])
        perdidas[s] = {t: round(v, 6) for t, v in por_tipo.items()}
        for modo in MODOS:
            dist[modo][s] = formas.ajustar(tipo, [(c[modo], c["real"]) for c in viejos])
    return dist, perdidas


# ---------------------------------------------------------------- examen y calibración
def indice_banda(p):
    for i in range(len(CORTES) - 2, -1, -1):
        if p >= CORTES[i]:
            return i
    return 0


def cumple(n, dicho, real, cal_casos=CAL_CASOS, cal_dif=CAL_DIF, cal_rel=CAL_REL):
    """Banda calibrada: casos suficientes y error chico, en puntos y en proporción (un 5% que sale 8% no sirve)."""
    error = abs(dicho - real)
    return n >= cal_casos and error < cal_dif and error < cal_rel * min(dicho, 1 - dicho)


def examinar(casos, dist, modo, limites=(CAL_CASOS, CAL_DIF, CAL_REL)):
    """{mercado: resumen} con los partidos desde CORTE de jugadores con MIN_PJ partidos o más."""
    salida = {}
    for s, filas in casos.items():
        filas = [c for c in filas if c["fecha"] >= j.CORTE and c["pj"] >= MIN_PJ]
        if not filas or s not in dist[modo]:
            continue
        for l in LINEAS[s]:
            probs = [formas.mas_y_empate(dist[modo][s], c[modo], l)[0] for c in filas]
            pasos = [c["real"] > l for c in filas]
            duela = [formas.ev.perdida(p, y) for p, y in zip(probs, pasos)]
            f = {"casos": len(filas), "error": g.media(duela), "dicho": g.media(probs), "paso": g.media(pasos)}
            for i, ref in enumerate(("ult5", "temporada", "posicion")):
                otro = [formas.ev.perdida(c["refs"][l][i], y) for c, y in zip(filas, pasos)]
                difs = [b - a for a, b in zip(duela, otro)]
                f[ref] = {"error": g.media(otro), "ic90": g.intervalo(filas, difs)}
            f["activo"] = len(filas) >= j.MIN_EXAMEN and all(f[r]["ic90"][0] > 0 for r in ("ult5", "temporada",
                                                                                           "posicion"))
            sumas = {}
            for p, y in zip(probs, pasos):
                t = sumas.setdefault(indice_banda(p), [0, 0.0, 0])
                t[0], t[1], t[2] = t[0] + 1, t[1] + p, t[2] + y
            f["bandas"] = [{"desde": CORTES[i], "casos": n, "dicho": round(d / n, 4), "real": round(r / n, 4),
                            "calibrado": cumple(n, d / n, r / n, *limites)}
                           for i, (n, d, r) in sorted(sumas.items())]
            salida[nombre(s, l)] = f
    return salida


# ---------------------------------------------------------------- para la página (S8)
def probabilidad(par, modo, stat, mu, linea, pj=MIN_PJ):
    """(probabilidad de MÁS de la línea, probabilidad de quedar igual, estado).
    estado: 'calibrada'; 'sin calibrar' o 'apagado' (entonces las probabilidades son None: no se muestran)."""
    mercado, d = nombre(stat, linea), par["dist"][modo].get(stat)
    if d is None or mercado not in par["usar"][modo]:
        return None, None, "sin calibrar"   # línea que no se examinó
    if not par["usar"][modo][mercado]:
        return None, None, "apagado"
    mas, empate = formas.mas_y_empate(d, mu, linea)
    banda = CORTES[indice_banda(mas)]
    if pj < MIN_PJ or not any(b["desde"] == banda and b["calibrado"] for b in par["bandas"][modo][mercado]):
        return None, None, "sin calibrar"
    return mas, empate, "calibrada"


def de_jugador(libro, liga, x, rival, en_casa, par, par_proy, titular=None):
    """{mercado: (probabilidad de más, estado)} de un jugador del libro (libro_de). titular None = sin alineación."""
    modo = "sin" if titular is None else "con"
    salida = {}
    for s in STATS:
        p = par["proy"].get(s) if s in NUEVOS else par_proy["stats"].get(s)
        if not p or not j.aplica(s, x) or len(x["partidos"]) < j.PREVIOS:
            continue
        base = libro.base(liga, x, s, p["peso"], rival, en_casa)
        mu = j.esperado(base, libro.minutos(x, p["peso"], titular), p["k"], p["rival"])
        for l in LINEAS[s]:
            mas, _, estado = probabilidad(par, modo, s, mu, l, len(x["partidos"]))
            salida[nombre(s, l)] = (mas, estado)
    return salida


# ---------------------------------------------------------------- programa
def informe(res, titulo):
    lineas = [titulo, "  %-16s %6s  %7s %7s %9s %8s  %s" % ("mercado", "casos", "Duela", "Últ.5", "Temporada",
                                                        "Posición", "dijo/pasó      estado")]
    for k, f in res.items():
        lineas.append("  %-16s %6d  %7.4f %7.4f %9.4f %8.4f  %5.1f/%5.1f%%   %s" % (
            k, f["casos"], f["error"], f["ult5"]["error"], f["temporada"]["error"], f["posicion"]["error"],
            100 * f["dicho"], 100 * f["paso"], "ACTIVO" if f["activo"] else "no demostrado"))
    lineas.append("Bandas de «más de»: dijo/pasó (casos). * = sin calibrar: no se muestra ese porcentaje.")
    for k, f in res.items():
        lineas.append("  %-16s %s" % (k, "  ".join("%.1f/%.1f (%d)%s" % (
            100 * b["dicho"], 100 * b["real"], b["casos"], "" if b["calibrado"] and f["activo"] else "*")
            for b in f["bandas"])))
    return "\n".join(lineas)


def principal(argv, raiz=util.RAIZ, hablar=util.hablar, parametros=PARAMETROS, proyecciones=j.PARAMETROS):
    db = historial.abrir(raiz)
    try:
        filas = j.cargar_filas(db)
    finally:
        db.close()
    if not filas:
        hablar("SOCCER: no hay datos de jugadores. Corre primero Cargar_SOCCER.cmd.")
        return 1
    base = json.loads(Path(proyecciones).read_text(encoding="utf-8"))["stats"]
    conf = (util.leer_json(Path(raiz) / "config.json", {}) or {}).get("soccer") or {}
    limites = (conf.get("cal_casos", CAL_CASOS), conf.get("cal_dif", CAL_DIF), conf.get("cal_rel", CAL_REL))
    ajustando = "--ajustar" in argv
    if ajustando:
        nuevas = proyecciones_nuevas(filas)
    else:
        par = json.loads(Path(parametros).read_text(encoding="utf-8"))
        nuevas = par["proy"]
    proy = {s: (nuevas.get(s) if s in NUEVOS else base.get(s)) for s in STATS}
    casos = recoger(filas, {s: p for s, p in proy.items() if p})
    if ajustando:
        dist, perdidas = ajustar_formas(casos)
        if not dist["sin"]:
            hablar("SOCCER: faltan partidos de jugador antes del %s para ajustar. No se guardó nada." % j.CORTE)
            return 1
        par = {"proy": nuevas, "dist": dist, "perdidas": perdidas}
    texto = ["Jugadores: ajuste antes de %s, examen desde esa fecha hasta %s, jugadores con %d partidos o más."
             % (j.CORTE, filas[-1]["fecha"], MIN_PJ),
             "Pérdida logarítmica: menos es mejor. Supone que el jugador juega."]
    resultados = {m: examinar(casos, par["dist"], m, limites) for m in MODOS}
    for modo, titulo in (("sin", "Sin alineación confirmada"), ("con", "Con alineación (se sabe quién es titular)")):
        res = resultados[modo]
        texto += ["", informe(res, titulo) if res else titulo + ": sin partidos de examen."]
    for s, por_tipo in par["perdidas"].items():
        texto.append("Forma de %-11s %-9s %s" % (s, par["dist"]["sin"][s]["tipo"], "  ".join(
            "%s %.5f" % x for x in por_tipo.items())))
    texto.append("Líneas fijas de prueba, sin momios: no se mide ventaja. Todo es práctica.")
    for linea in texto:
        hablar(linea)
    if ajustando:  # regla 6 del plan: lo que no gana a una referencia simple no se activa
        par["usar"] = {m: {k: f["activo"] for k, f in r.items()} for m, r in resultados.items()}
        par["bandas"] = {m: {k: f["bandas"] for k, f in r.items()} for m, r in resultados.items()}
        Path(parametros).write_text(json.dumps(par, separators=(",", ":")) + "\n", encoding="utf-8")
    (Path(raiz) / "datos" / "soccer_examen_probabilidades.txt").write_text("\n".join(texto) + "\n",
                                                                           encoding="utf-8")
    hablar("SOCCER: resultado guardado en datos\\soccer_examen_probabilidades.txt")
    return 0


if __name__ == "__main__":
    util.hablar("== SOCCER: probabilidades de jugador ==")
    sys.exit(principal(sys.argv[1:]))
