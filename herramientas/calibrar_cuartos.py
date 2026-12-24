"""Prueba los cuartos contra tus temporadas y guarda en parametros_cuartos.json solo lo que mejora.

Los partidos se ordenan por fecha: 50% para ajustar, 25% para elegir (validación) y 25% para la prueba final.
No descarga nada ni cambia la proyección del partido. Deja una copia del resultado en datos/resultado_cuartos.txt.
"""
import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from sports.nba import cuartos as c, datos, modelo as m  # noqa: E402
from sports.nba.proyeccion import PARAMETROS  # noqa: E402

VIDAS = (90, 180, 365)
KS = (10, 20, 40, 80, 160, 320, 640)
BETAS = (0.0, 0.1, 0.2, 0.3, 0.45, 0.6)
lineas = []


def decir(t=""):
    lineas.append(t)
    print(t, flush=True)


def proyecciones(juegos):
    """La proyección de la fase 2 para cada partido, con solo el pasado: {id: (margen, total, b)}."""
    temps = sorted({j["temp"] for j in juegos})
    desde = temps[1] if len(temps) > 1 else temps[0]
    filas = m.recorrer(juegos, PARAMETROS["modelo"], desde)
    evaluados = [j for j in juegos if j["temp"] >= desde][-len(filas):]
    salida = {}
    for j, f in zip(evaluados, filas):
        assert f["margen"] == j["pl"] - j["pv"], "las filas no corresponden a los partidos"
        margen, total = m.predecir(f, PARAMETROS["mezcla"])
        salida[j["id"]] = (margen, total, f["bl"] - f["bv"])
    return salida


def rasgos(todos, base, proy, vida):
    """Recorre por fecha y junta, para cada partido proyectado, lo que se sabía antes de jugarlo."""
    estado = c.Estado(vida)
    jugadores = {j["id"]: j for j in base}
    hist, ajuste, hecho, previos = m.Historia(), None, None, []
    filas, i = [], 0
    while i < len(todos):
        dia = todos[i]["dia"]
        hoy = []
        while i < len(todos) and todos[i]["dia"] == dia:
            hoy.append(todos[i])
            i += 1
        if any(j["id"] in proy for j in hoy) and previos and (hecho is None or (dia - hecho).days >= 30):
            ajuste, hecho = m.Ajuste(previos, hist, dia, PARAMETROS["modelo"]), dia
            valores = {k: float(ajuste.jug[col]) for k, col in ajuste.col.items()}
        for j in hoy:
            if j["id"] not in proy or not ajuste:
                continue
            rot = []
            for t in (j["local"], j["visita"]):
                rep = m.reparto({k: hist.esperados(k) for k in jugadores[j["id"]]["jug"][t]})
                rot.append(estado.rotacion(rep, valores))
            s, w = estado.rasgos(j["local"], j["visita"], dia)
            margen, total, b = proy[j["id"]]
            filas.append({"j": j, "M": margen, "T": total, "b": b, "s": s, "w": w, "rot": rot[0] - rot[1],
                          "parte": estado.parte_total(), "liga": estado.liga / max(estado.n, 1),
                          "frec_ot": estado.prorrogas / estado.n if estado.n else 0.06,
                          "pts_ot": estado.extra / estado.prorrogas if estado.prorrogas else 22.0})
        for j in hoy:
            estado.agregar(j)
            if j["id"] in jugadores:
                hist.agregar(jugadores[j["id"]])
                previos.append(jugadores[j["id"]])
    return filas


def apilar(filas):
    d = {k: np.array([f[k] for f in filas]) for k in ("M", "T", "b", "s", "w", "rot", "parte", "liga")}
    d["real"] = np.array([f["j"]["q"] for f in filas])
    ot = np.array([f["frec_ot"] * f["pts_ot"] for f in filas])
    d["reg"] = d["T"] - ot
    return d


def ajustar_reparto(d, idx):
    """Qué parte de la ventaja cae en cada cuarto (a), ventaja de local (h) y noches seguidas (d)."""
    X = np.column_stack([d["M"][idx], np.ones(len(idx)), d["b"][idx]])
    real = d["real"][idx, 0] - d["real"][idx, 1]
    castigo = np.diag([400.0, 100.0, 100.0])
    previo = np.array([0.25, 0.0, 0.0])
    coef = [np.linalg.solve(X.T @ X + castigo, X.T @ real[:, q] + castigo @ previo) for q in range(4)]
    return {"a": [float(x[0]) for x in coef], "h": [float(x[1]) for x in coef], "d": [float(x[2]) for x in coef]}


def predecir(d, p):
    q = c.medias(d["M"], d["reg"], d["b"], d["parte"], p)
    q = q + c.efectos(d["s"], d["w"], p["modo"], p, q.sum(axis=-1), d["parte"])
    dif = p["beta_rotacion"] * d["rot"]
    return q + np.stack([dif / 2, -dif / 2], axis=1)


def errores(d, pred):
    """Error medio por partido de los puntos de cada equipo en cada cuarto."""
    return np.abs(pred - d["real"]).mean(axis=(1, 2))


def mejora(antes, despues, semilla=1):
    """(puntos que baja el error, extremo bajo y alto del intervalo de 90%)."""
    dif = antes - despues
    rng = np.random.default_rng(semilla)
    muestras = [dif[rng.integers(0, len(dif), len(dif))].mean() for _ in range(2000)]
    return float(dif.mean()), float(np.percentile(muestras, 5)), float(np.percentile(muestras, 95))


def resumen(d, pred, idx):
    real, q = d["real"][idx], pred[idx]
    mitad = lambda x: np.stack([x[..., :2].sum(-1), x[..., 2:].sum(-1)], -1)  # noqa: E731
    return (np.abs(q - real).mean(), np.abs((q[:, 0] - q[:, 1]) - (real[:, 0] - real[:, 1])).mean(),
            np.abs(q.sum(1) - real.sum(1)).mean(), np.abs(mitad(q) - mitad(real)).mean())


def revisar_minutos(db):
    """Compara los minutos de la jugada por jugada con los de la caja del partido."""
    r = db.execute("SELECT AVG(ABS(j.min - s.seg/60.0)), COUNT(*) FROM jugadores j JOIN "
                   "(SELECT partido,id,SUM(segundos) seg FROM minutos GROUP BY partido,id) s "
                   "ON s.partido=j.partido AND s.id=j.id WHERE j.min>0").fetchone()
    return r[0], r[1]


def calibrar(db):
    todos, base = c.cargar(db), m.cargar(db)
    ids = {j["id"] for j in base}
    todos = [j for j in todos if j["id"] in ids]
    base = [j for j in base if j["id"] in {x["id"] for x in todos}]
    if len(todos) < 1000:
        decir("Faltan datos: hay %d partidos y se necesitan 1000. Ejecuta Cargar_historial.cmd." % len(todos))
        return None
    fiables = sum(c.periodos_fiables(j) for j in todos)
    dif_min, filas_min = revisar_minutos(db)
    decir("Partidos: %d · con tabla 'periodos' fiable: %d" % (len(todos), fiables))
    decir("Tabla 'minutos': " + ("vacía" if not filas_min else
                                  "diferencia media con la caja: %.1f minutos por jugador" % dif_min))
    usar_minutos = bool(filas_min) and dif_min <= 2.0
    usar_periodos = fiables >= 0.6 * len(todos)

    decir("Calculando la proyección de cada partido (varios minutos)...")
    proy = proyecciones(base)
    mejor = {}      # modo -> (error en validación, parámetros, datos)
    for vida in VIDAS:
        decir("  revisando memoria de %d días..." % vida)
        d = apilar(rasgos(todos, base, proy, vida))
        n = len(d["M"])
        ajuste, valid = np.arange(n // 2), np.arange(n // 2, 3 * n // 4)
        p0 = dict(c.BASE, vida_media=vida, **ajustar_reparto(d, ajuste))
        opciones = [dict(p0, modo="liga")] + [dict(p0, modo="equipo", k=k) for k in KS]
        if usar_periodos:
            opciones += [dict(p0, modo="ritmo", k_ritmo=a, k_efic=e) for a in KS for e in KS]
        for p in opciones:
            err = errores(d, predecir(d, p))[valid].mean()
            if p["modo"] not in mejor or err < mejor[p["modo"]][0]:
                mejor[p["modo"]] = (err, p, d)

    _, p_liga, d = mejor["liga"]
    n = len(d["M"])
    ajuste, valid, final = np.arange(n // 2), np.arange(n // 2, 3 * n // 4), np.arange(3 * n // 4, n)
    decir("\nPartidos: %d para ajustar, %d para elegir, %d para la prueba final" % (len(ajuste), len(valid), len(final)))
    e_liga = errores(d, predecir(d, p_liga))
    elegido, dd = p_liga, d
    candidatos = sorted((v for k, v in mejor.items() if k != "liga"), key=lambda v: v[0])
    for modo, texto in (("equipo", "Efecto de equipo (puntos)"), ("ritmo", "Ritmo y eficiencia (periodos)")):
        if modo not in mejor:
            decir("%s: no probado (pocos partidos con 'periodos')." % texto)
            continue
        _, p, dm = mejor[modo]
        g = mejora(errores(dm, predecir(dm, dict(p, modo="liga")))[final], errores(dm, predecir(dm, p))[final])
        decir("%s: mejora %+.3f puntos por cuarto en la prueba final (90%%: %+.3f a %+.3f)" % ((texto,) + g))
    if candidatos:
        _, p, dm = candidatos[0]                       # elegido solo con validación
        sin = errores(dm, predecir(dm, dict(p, modo="liga")))
        con = errores(dm, predecir(dm, p))
        if con[valid].mean() < sin[valid].mean() and mejora(sin[final], con[final])[1] > 0:
            elegido, dd = p, dm
    decir("-> Efecto por equipo: " + ("ACTIVADO (%s)" % elegido["modo"] if elegido["modo"] != "liga"
                                      else "DESACTIVADO, se usa el perfil de la liga"))

    if usar_minutos:
        beta = min(BETAS, key=lambda b: errores(dd, predecir(dd, dict(elegido, beta_rotacion=b)))[valid].mean())
        if beta:
            g = mejora(errores(dd, predecir(dd, elegido))[final],
                       errores(dd, predecir(dd, dict(elegido, beta_rotacion=beta)))[final])
            decir("Rotación por cuarto: mejora %+.3f (90%%: %+.3f a %+.3f)" % g)
            if g[1] > 0:
                elegido = dict(elegido, beta_rotacion=beta)
    else:
        decir("Rotación por cuarto: no probada (los minutos por periodo no cuadran o faltan).")
    decir("-> Rotación: " + ("ACTIVADA" if elegido["beta_rotacion"] else "DESACTIVADA"))

    pred = predecir(dd, elegido)
    parejo = np.repeat((np.stack([dd["T"] + dd["M"], dd["T"] - dd["M"]], 1) / 8)[..., None], 4, axis=2)
    decir("\nPrueba final: error medio en puntos (menor es mejor)")
    decir("%-20s %8s %8s %8s %8s" % ("Método", "Equipo/C", "Spread/C", "Total/C", "Equipo/M"))
    for nombre, x in (("Duela", pred), ("Reparto parejo", parejo), ("Promedio de la liga", dd["liga"])):
        decir("%-20s %8.3f %8.3f %8.3f %8.3f" % ((nombre,) + resumen(dd, x, final)))

    # con las decisiones tomadas, el reparto se vuelve a ajustar con todos los partidos
    elegido = dict(elegido, **ajustar_reparto(dd, np.arange(n)))
    pred = predecir(dd, elegido)
    res = (dd["real"] - pred).reshape(n, 8)
    sigma_reg = float(np.std(res[:, :4].sum(1) - res[:, 4:].sum(1)))
    frec = float(np.mean([j["prorroga"] for j in todos]))
    con_ot = [j["extra"] for j in todos if j["prorroga"]]
    elegido.update({"cov": np.cov(res.T).tolist(), "sigma_reg": sigma_reg, "frec_ot": frec,
                    "pts_ot": float(np.mean(con_ot)) if con_ot else 22.0,
                    "norma_ot": float(np.mean(np.exp(-dd["M"] ** 2 / (2 * sigma_reg ** 2)))),
                    "partidos_prueba": int(len(final))})
    decir("\nPrórrogas en tus datos: %.1f%% de los partidos" % (100 * frec))
    decir("Ventaja proyectada que cae en cada cuarto: " + ", ".join("%.0f%%" % (100 * a) for a in elegido["a"]))
    return elegido


def main():
    db = datos.abrir(RAIZ)
    p = calibrar(db)
    db.close()
    if p:
        c.RUTA.write_text(json.dumps(p, indent=1), encoding="utf-8")
        decir("\nGuardado en sports/nba/parametros_cuartos.json. Ahora ejecuta Actualizar.cmd.")
    (RAIZ / "datos" / "resultado_cuartos.txt").write_text("\n".join(lineas), encoding="utf-8")
    print("\nCopia de este resultado: datos\\resultado_cuartos.txt")
    return 0 if p else 1


if __name__ == "__main__":
    sys.exit(main())
