"""A2: ¿la corrección de minutos mejora o empeora los picks? Compara apagada contra encendida en los mismos casos.

Solo usa fechas posteriores a las del ajuste. No cambia nada: escribe datos/resultado_picks_minutos.txt."""
import sys
from datetime import date
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import util  # noqa: E402
from herramientas import calibrar_picks  # noqa: E402
from herramientas.probar_argumentos import intervalo  # noqa: E402
from sports.nba import datos, picks  # noqa: E402

DESDE = "2025-11-05"  # la corrección se ajustó con partidos anteriores


def medir(hist, cfg, marcadores):
    """(principal, altas). principal: {caso: (fallo de la probabilidad, fallo de minutos)} en la línea principal,
    que es la misma con y sin corrección. altas: [(probabilidad dicha, acierto)]."""
    dias = sorted({f["dia"] for filas in hist.values() for f in filas})
    primero = sum(d < DESDE for d in dias)
    principal, altas = {}, []
    reales = {(j, f["dia"]): f["min"] for j, filas in hist.items() for f in filas}
    quien = {(f["dia"], f["pid"], id(f)): j for j, filas in hist.items() for f in filas}

    def ver(**c):
        cd, ultimo = c["cd"], c["previas"][-1]
        j = quien[(ultimo["dia"], ultimo["pid"], id(ultimo))]
        if cfg["alta_min"] <= cd["p"] <= cfg["alta_max"]:
            altas.append((cd["p"], c["gano"]))
        if not cd["alterna"]:
            principal[(c["dia"], j, c["mercado"])] = ((cd["p"] - c["gano"]) ** 2,
                                                     abs(float(c["minutos"].mean()) - reales[(j, c["dia"])]))

    calibrar_picks.medir(hist, cfg, desde=(primero + 0.5) / max(len(dias), 1), objetivo=marcadores, ver=ver)
    return principal, altas


def reporte(antes, despues):
    comunes = sorted(set(antes[0]) & set(despues[0]))
    if len(comunes) < 1000:
        return ["Hay muy pocos partidos para probar. Ejecuta primero Cargar_historial.cmd."]
    medio = comunes[len(comunes) // 2][0]
    sale = ["Fechas desde %s. Mismos %d casos sin y con corrección. En los dos, menos es mejor." % (DESDE, len(comunes))]
    for i, nombre, factor in ((0, "Fallo de la probabilidad", 1000), (1, "Fallo de minutos", 1)):
        gana = [(k[0], factor * (antes[0][k][i] - despues[0][k][i])) for k in comunes]
        bajo, alto = intervalo(gana)
        mitades = [float(np.mean([v for d, v in gana if (d < medio) is m] or [0])) for m in (True, False)]
        estado = "MEJORA" if bajo > 0 and min(mitades) > 0 else "EMPEORA" if alto < 0 else "NO SE SABE"
        sale.append("  %-26s %-10s sin %.3f | con %.3f | mejora de %+.3f a %+.3f | mitades %+.3f y %+.3f" % (
            nombre, estado, factor * np.mean([antes[0][k][i] for k in comunes]),
            factor * np.mean([despues[0][k][i] for k in comunes]), bajo, alto, *mitades))
    for nombre, (_, altas) in (("sin", antes), ("con", despues)):
        if altas:
            sale.append("  Alta probabilidad %s corrección: Duela decía %.1f%% y pasó %.1f%% (%d casos)." % (
                nombre, 100 * np.mean([p for p, _ in altas]), 100 * np.mean([g for _, g in altas]), len(altas)))
    return sale


def main():
    cfg = dict(picks.CFG, **(util.cargar_config(RAIZ).get("picks") or {}))
    cfg["simulaciones"] = 2000
    db = datos.abrir(RAIZ)
    hist = picks.historial(db, datos.hoy_nba(util.ahora_utc()))
    if not hist:
        print("No hay tiros por jugador. Ejecuta primero Cargar_historial.cmd.")
        return 1
    marcadores = calibrar_picks.marcadores(db)
    print("Calculando dos veces... tarda bastante y la pantalla puede quedarse quieta. No la cierres.", flush=True)
    antes = medir(hist, dict(cfg, ajuste_minutos=False), marcadores)
    print("Primera mitad del trabajo lista.", flush=True)
    despues = medir(hist, dict(cfg, ajuste_minutos=True), marcadores)
    texto = "\n".join(["Prueba de picks con minutos corregidos, " + date.today().isoformat(), ""]
                      + reporte(antes, despues))
    ruta = RAIZ / "datos" / "resultado_picks_minutos.txt"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    print("\n" + texto + "\n\nGuardado en datos\\resultado_picks_minutos.txt. Manda ese archivo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
