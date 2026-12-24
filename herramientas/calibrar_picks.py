"""Compara la probabilidad de los candidatos con lo que pasó, avanzando por fecha (solo con lo anterior)."""
import json
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util  # noqa: E402
from sports.nba import datos, picks  # noqa: E402


def medir(hist, cfg, desde=0.6, cada=3):
    """{mercado: {banda: {casos, predicho, real}}}. Sin bajas ni rival: mide la base de la simulación."""
    dias = sorted({f["dia"] for filas in hist.values() for f in filas})
    if not dias:
        return {}
    corte, rng, suma = dias[int(len(dias) * desde)], np.random.default_rng(1), {}
    for filas in hist.values():
        for i in range(cfg["min_partidos"], len(filas), cada):
            real = filas[i]
            previas = filas[:i]
            if real["dia"] < corte or np.mean([f["min"] for f in previas[-10:]]) < cfg["minutos_min"]:
                continue
            sim = picks.mercados(picks.simular(previas, cfg, rng))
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
    return {k: {b: {"casos": n, "predicho": round(p / n, 3), "real": round(r / n, 3)}
                for b, (n, p, r) in sorted(v.items())} for k, v in suma.items()}


def main():
    cfg = dict(picks.CFG, **(util.cargar_config(RAIZ).get("picks") or {}))
    cfg["simulaciones"] = 2000  # menos que al proyectar, para que termine pronto
    hist = picks.historial(datos.abrir(RAIZ), datos.hoy_nba(util.ahora_utc()))
    tabla = medir(hist, cfg)
    if not tabla:
        print("No hay tiros por jugador. Ejecuta primero Cargar_historial.cmd.")
        return 1
    print("Mercado Banda Casos Predicho Real  Estado")
    for k, v in tabla.items():
        for b, c in v.items():
            ok = c["casos"] >= cfg["cal_casos"] and abs(c["predicho"] - c["real"]) < cfg["cal_dif"]
            print("%-7s %3s%% %6d %7.1f%% %5.1f%%  %s" % (k, b, c["casos"], 100 * c["predicho"], 100 * c["real"],
                                                      "cumple" if ok else "práctica"))
    picks.CALIBRACION.write_text(json.dumps(tabla, indent=1), encoding="utf-8")
    print("Guardado. Ahora ejecuta Actualizar.cmd.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
