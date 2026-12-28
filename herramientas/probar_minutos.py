"""A2: ¿se puede fallar menos en los minutos? Se ajusta con las fechas viejas y se examina en las más nuevas.

No cambia nada de Duela: solo escribe datos/resultado_minutos.txt. Igual que la calibración, supone que antes del
partido se sabía quién no iba a jugar."""
import sys
from bisect import bisect_left
from datetime import date
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util  # noqa: E402
from herramientas import calibrar_picks  # noqa: E402
from herramientas.probar_argumentos import intervalo  # noqa: E402
from sports.nba import datos, picks  # noqa: E402

AJUSTE = 0.6      # parte de las fechas para ajustar; el resto es el examen
MEJORA_MIN = 0.05  # minutos; menos que esto no vale la pena
GRUPOS = (("Solo corregir el sesgo", ()),
          ("Descanso", ("seguidas_titular", "seguidas_banca", "regreso")),
          ("Palizas", ("paliza_titular", "paliza_banca")),
          ("Cambios de rotación", ("ultimo", "ultimos3", "ultimos10")),
          ("Todo junto", ("seguidas_titular", "seguidas_banca", "regreso", "paliza_titular", "paliza_banca",
                          "ultimo", "ultimos3", "ultimos10")))


def datos_de(previas, base, seguidas, margen, dia, cfg):
    """Lo que se sabe antes del partido. base: minutos que Duela proyecta hoy."""
    mins = [f["min"] for f in previas[-10:]]
    titular = base >= cfg["min_titular"]
    paliza = max(abs(margen) - 6, 0)
    return {"seguidas_titular": float(seguidas and titular), "seguidas_banca": float(seguidas and not titular),
            "regreso": float((date.fromisoformat(dia) - date.fromisoformat(previas[-1]["dia"])).days
                             >= cfg["dias_regreso"]),
            "paliza_titular": paliza if titular else 0.0, "paliza_banca": 0.0 if titular else paliza,
            "ultimo": mins[-1] - base, "ultimos3": float(np.mean(mins[-3:])) - base,
            "ultimos10": float(np.mean(mins)) - base}


def casos(hist, cfg, marcadores):
    """[(día, minutos reales, minutos de Duela, datos)] avanzando por fecha."""
    dias = sorted({f["dia"] for filas in hist.values() for f in filas})
    fechas = {j: [f["dia"] for f in filas] for j, filas in hist.items()}
    jugaron, juegos = {}, {}
    for j, filas in hist.items():
        for f in filas:
            jugaron.setdefault((f["pid"], f["eq"]), []).append(j)
            juegos.setdefault(f["eq"], {})[f["pid"]] = (f["dia"], f["rival"])
    juegos = {e: sorted((d, pid, r) for pid, (d, r) in v.items()) for e, v in juegos.items()}
    rng, sale = np.random.default_rng(1), []
    for dia in dias:
        antes_de = {j: filas[:bisect_left(fechas[j], dia)] for j, filas in hist.items()}
        antes_de = {j: f for j, f in antes_de.items() if f}
        for eq, lista in juegos.items():
            i = bisect_left(lista, (dia,))
            if i == len(lista) or lista[i][0] != dia or not i:
                continue
            _, pid, rival = lista[i]
            ids = {p for _, p, _ in lista[max(0, i - 10):i]}
            presentes = set(jugaron[(pid, eq)])
            plantilla = {j for p in ids for j in jugaron[(p, eq)] if j in antes_de and antes_de[j][-1]["eq"] == eq}
            prob = {j: float(j in presentes) for j in plantilla | (presentes & set(antes_de))}
            libres, _, _, _, parte = picks.reparto_bajas(antes_de, eq, prob, ids, rng, 1)
            seguidas = (date.fromisoformat(dia) - date.fromisoformat(lista[i - 1][0])).days == 1
            propios, ajenos = marcadores.get((dia, eq)), marcadores.get((dia, rival))
            margen = propios - ajenos if propios is not None and ajenos is not None else 0.0
            for j in sorted(presentes & set(antes_de)):
                previas = antes_de[j]
                if len(previas) < cfg["min_partidos"] or np.mean([f["min"] for f in previas[-10:]]) < cfg["minutos_min"]:
                    continue
                mins = np.array([f["min"] for f in previas[-30:]], float)
                w = cfg["peso_reciente"] ** np.arange(len(mins) - 1, -1, -1)
                media = float(w @ mins / w.sum())
                nuevo = picks.cambio_de_rol(mins, media, cfg)
                base = (media if nuevo is None else nuevo) + float(libres[0]) * parte.get(j, 0.0)
                base = float(np.clip(base, 1, 44))
                sale.append((dia, hist[j][len(previas)]["min"], base,
                             datos_de(previas, base, seguidas, margen, dia, cfg)))
    return sale


def ajustar(x, y):
    """Pesos que minimizan el fallo promedio (mínimos cuadrados repetidos, menos sensible a partidos raros)."""
    w = np.ones(len(y))
    for _ in range(20):
        r = np.sqrt(w)
        b = np.linalg.lstsq(x * r[:, None], y * r, rcond=None)[0]
        w = 1 / np.maximum(np.abs(y - x @ b), 0.5)
    return b


def reporte(todos):
    if len(todos) < 1000:
        return ["Hay muy pocos partidos para probar. Ejecuta primero Cargar_historial.cmd."]
    orden = sorted(c[0] for c in todos)
    corte = orden[int(len(orden) * AJUSTE)]
    viejos = [c for c in todos if c[0] < corte]
    nuevos = [c for c in todos if c[0] >= corte]
    if not viejos or not nuevos:
        return ["Hay muy pocas fechas para probar."]
    medio = sorted(c[0] for c in nuevos)[len(nuevos) // 2]
    tabla = lambda cs, ks: np.array([[1.0] + [c[3][k] for k in ks] for c in cs])  # noqa: E731
    real = np.array([c[1] for c in nuevos])
    base = np.array([c[2] for c in nuevos])
    antes = np.abs(real - base)
    sale = ["Ajuste antes de %s (%d casos); examen desde esa fecha (%d casos)." % (corte, len(viejos), len(nuevos)),
            "Hoy Duela falla %.3f minutos por jugador en el examen." % antes.mean()]
    for nombre, ks in GRUPOS:
        b = ajustar(tabla(viejos, ks), np.array([c[1] - c[2] for c in viejos]))
        ahora = np.abs(real - np.clip(base + tabla(nuevos, ks) @ b, 1, 44))
        gana = [(c[0], float(a - n)) for c, a, n in zip(nuevos, antes, ahora)]
        bajo, alto = intervalo(gana)
        mitades = [float(np.mean([v for d, v in gana if (d < medio) is m] or [0])) for m in (True, False)]
        sirve = np.mean([v for _, v in gana]) >= MEJORA_MIN and bajo > 0 and min(mitades) > 0
        sale.append("  %-24s %-8s falla %.3f | mejora %+.3f (de %+.3f a %+.3f) | mitades %+.3f y %+.3f" % (
            nombre, "SIRVE" if sirve else "NO SIRVE", ahora.mean(), antes.mean() - ahora.mean(), bajo, alto, *mitades))
        sale.append("      pesos: " + " ".join("%s=%.4f" % (k, v) for k, v in zip(("base",) + ks, b)))
    return sale


def main():
    cfg = dict(picks.CFG, **(util.cargar_config(RAIZ).get("picks") or {}))
    db = datos.abrir(RAIZ)
    hist = picks.historial(db, datos.hoy_nba(util.ahora_utc()))
    print("Calculando... puede tardar varios minutos y la pantalla quedarse quieta. No la cierres.", flush=True)
    todos = casos(hist, cfg, calibrar_picks.marcadores(db)) if hist else []
    texto = "\n".join(["Prueba de minutos, " + date.today().isoformat(), ""] + reporte(todos))
    ruta = RAIZ / "datos" / "resultado_minutos.txt"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    print("\n" + texto + "\n\nGuardado en datos\\resultado_minutos.txt. Manda ese archivo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
