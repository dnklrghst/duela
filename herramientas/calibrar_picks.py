"""Compara la probabilidad de los candidatos con lo que pasó, avanzando por fecha (solo con lo anterior)."""
import json
import sys
from bisect import bisect_left
from datetime import date
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util  # noqa: E402
from sports.nba import datos, picks  # noqa: E402
from sports.nba import modelo as m  # noqa: E402
from sports.nba.proyeccion import PARAMETROS  # noqa: E402


def marcadores(db):
    """{(día, equipo): puntos que el modelo habría proyectado usando solo el pasado}."""
    juegos = m.cargar(db)
    if not juegos:
        return {}
    sale = {}
    for f in m.recorrer(juegos, PARAMETROS["modelo"], min(j["temp"] for j in juegos) + 1):
        margen, total = m.predecir(f, PARAMETROS["mezcla"])
        sale[(f["dia"].isoformat(), f["local"])] = (total + margen) / 2
        sale[(f["dia"].isoformat(), f["visita"])] = (total - margen) / 2
    return sale


def medir(hist, cfg, desde=0.6, cada=3, objetivo=None, ver=None):
    """{mercado: {banda: {casos, predicho, real}}}, con las bajas y el rival de cada fecha.

    Supone que antes del partido se sabía quién no iba a jugar. No incluye el riesgo de paliza."""
    dias = sorted({f["dia"] for filas in hist.values() for f in filas})
    if not dias:
        return {}
    fechas = {j: [f["dia"] for f in filas] for j, filas in hist.items()}
    jugaron, juegos = {}, {}
    for j, filas in hist.items():
        for f in filas:
            jugaron.setdefault((f["pid"], f["eq"]), []).append(j)
            juegos.setdefault(f["eq"], set()).add((f["dia"], f["pid"]))
    juegos = {e: sorted(v) for e, v in juegos.items()}
    corte, rng, suma = int(len(dias) * desde), np.random.default_rng(1), {}
    n, rivales = cfg["simulaciones"], {}
    for num, dia in enumerate(dias[corte:]):
        antes_de = {j: filas[:bisect_left(fechas[j], dia)] for j, filas in hist.items()}
        antes_de = {j: f for j, f in antes_de.items() if f}
        if num % 7 == 0:
            rivales = picks.factores_rival(antes_de, cfg["previo_rival"])
        for eq, lista in juegos.items():
            hoy = [pid for d, pid in lista if d == dia]
            if not hoy:
                continue
            ids = {pid for d, pid in lista[:bisect_left(lista, (dia, ""))][-10:]}
            presentes = set(jugaron[(hoy[0], eq)])
            plantilla = {j for pid in ids for j in jugaron[(pid, eq)]
                         if j in antes_de and antes_de[j][-1]["eq"] == eq}
            prob = {j: float(j in presentes) for j in plantilla | (presentes & set(antes_de))}
            libres_min, libres_tiros, _, _, parte = picks.reparto_bajas(antes_de, eq, prob, ids, rng, n)
            uso = 1 + cfg["uso_por_baja"] * np.clip(libres_tiros / 88, 0, 0.4)
            activos = sorted(presentes & set(antes_de))

            def jugar(j, factor):
                previas = antes_de[j]
                regreso = (date.fromisoformat(dia) - date.fromisoformat(previas[-1]["dia"])).days >= cfg["dias_regreso"]
                contra = hist[j][len(previas)]["rival"]
                propios, ajenos = (objetivo or {}).get((dia, eq)), (objetivo or {}).get((dia, contra))
                antes_eq = [d for d, _ in lista if d < dia]
                sin = (date.fromisoformat(dia) - date.fromisoformat(antes_eq[-1])).days if antes_eq else None
                ajuste = None if sin is None or sin >= cfg["dias_regreso"] else {
                    "seguidas": sin == 1, "dia": dia, "dudoso": False,
                    "margen": propios - ajenos if propios is not None and ajenos is not None else 0.0}
                cruda = picks.simular(previas, cfg, rng, 0.0, libres_min * parte[j], uso * factor,
                                      rivales.get(contra), regreso, ajuste)
                return dict(picks.mercados(cruda), min=cruda["min"])

            sims = {j: jugar(j, 1.0) for j in activos}
            factor = picks.factor_marcador(sum(float(s["pts"].mean()) for s in sims.values()),
                                           (objetivo or {}).get((dia, eq)), cfg)
            if factor != 1:
                sims = {j: jugar(j, factor) for j in activos}
            for j in activos:
                previas = antes_de[j]
                real = hist[j][len(previas)]
                if (len(previas) < cfg["min_partidos"] or len(previas) % cada
                        or np.mean([f["min"] for f in previas[-10:]]) < cfg["minutos_min"]):
                    continue
                sim = sims[j]
                for k, partes in picks.MERCADOS.items():
                    antes = [sum(f[c] for c in partes) for f in previas]
                    if np.median(antes[-10:]) < 1:
                        continue
                    vino = sum(real[c] for c in partes)
                    for cd in picks.candidatos(sim[k], antes, cfg):
                        s = suma.setdefault(k, {}).setdefault(picks.banda(cd["p"]), [0, 0.0, 0])
                        s[0] += 1
                        s[1] += cd["p"]
                        s[2] += int(vino > cd["linea"] if cd["lado"] == "más" else vino < cd["linea"])
                        if ver:  # para herramientas/probar_argumentos.py
                            ver(dia=dia, eq=eq, j=j, mercado=k, cd=cd, previas=previas, antes=antes, sim=sim[k],
                                minutos=sim["min"], rivales=rivales.get(real["rival"]) or {},
                                extra=float(np.mean(libres_min * parte[j])), rival=real["rival"],
                                gano=int(vino > cd["linea"] if cd["lado"] == "más" else vino < cd["linea"]))
    return {k: {b: {"casos": c, "predicho": round(p / c, 3), "real": round(r / c, 3)}
                for b, (c, p, r) in sorted(v.items())} for k, v in suma.items()}


def main():
    cfg = dict(picks.CFG, **(util.cargar_config(RAIZ).get("picks") or {}))
    cfg["simulaciones"] = 2000  # menos que al proyectar, para que termine pronto
    db = datos.abrir(RAIZ)
    hist = picks.historial(db, datos.hoy_nba(util.ahora_utc()))
    print("Calculando... la pantalla puede quedarse quieta varios minutos. No la cierres.", flush=True)
    tabla = medir(hist, cfg, objetivo=marcadores(db))
    if not tabla:
        print("No hay tiros por jugador. Ejecuta primero Cargar_historial.cmd.")
        return 1
    print("Con bajas y rival de cada fecha.")
    print("Mercado Banda Casos Predicho Real  Estado")
    for k, v in tabla.items():
        for b, c in v.items():
            ok = c["casos"] >= cfg["cal_casos"] and abs(c["predicho"] - c["real"]) < cfg["cal_dif"]
            print("%-7s %3s%% %6d %7.1f%% %5.1f%%  %s" % (k, b, c["casos"], 100 * c["predicho"], 100 * c["real"],
                                                      "cumple" if ok else "práctica"))
    picks.CALIBRACION.write_text(json.dumps(dict(tabla, _version=picks.VERSION_CAL), indent=1), encoding="utf-8")
    print("Guardado. Ahora ejecuta Actualizar.cmd.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
