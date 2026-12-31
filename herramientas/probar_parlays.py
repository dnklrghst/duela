"""¿Los parlays recomendados de NBA y NHL pegan lo que Duela dice? Los arma como si fuera cada día pasado, solo
con lo anterior. No cambia nada de Duela: escribe datos/resultado_parlays.txt."""
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from core import parlay, util  # noqa: E402

DIAS_NBA = 200  # jornadas más recientes que se simulan (más tarda demasiado)


class Plantel:
    """Lo que picks.partido necesita saber de las plantillas en un día pasado."""

    def __init__(self, dia, plantillas):
        self.dia, self.plantillas = dia, plantillas

    def activos(self, equipo):
        return set(self.plantillas.get(equipo, {}))


def renglon(titulo, parlays):
    """parlays = [(probabilidad dicha, [(p, pegó)])]."""
    if not parlays:
        return ["%s: no salió ningún parlay." % titulo]
    piernas = [x for _, ps in parlays for x in ps]
    dicho = sum(p for p, _ in parlays) / len(parlays)
    paso = sum(all(g for _, g in ps) for _, ps in parlays) / len(parlays)
    return ["%s: %d parlays" % (titulo, len(parlays)),
            "  Parlay completo: Duela decía %.1f%% y pegó %.1f%%" % (100 * dicho, 100 * paso),
            "  Cada pick: decía %.1f%% y pasó %.1f%% (%d picks)" % (
                100 * sum(p for p, _ in piernas) / len(piernas), 100 * sum(g for _, g in piernas) / len(piernas),
                len(piernas))]


def nhl(raiz=RAIZ, temporadas=None):
    from sports.nhl import evaluar as ev, examen_mercados as ex, historial, mercados as me, modelo as m
    from sports.nhl import pagina as pg
    db = historial.abrir(raiz)
    try:
        partidos = m.cargar_partidos(db)
    finally:
        db.close()
    if not partidos:
        return ["NHL: no hay historial. Corre Cargar_NHL.cmd."]
    par = json.loads(ev.PARAMETROS.read_text(encoding="utf-8"))
    ajustes = json.loads(ex.PARAMETROS.read_text(encoding="utf-8"))
    activos = [n for n, v in ajustes["usar"].items() if v == "Modelo"]
    try:
        tablas = pg.examen(pg.INFORME.read_text(encoding="utf-8"))
    except OSError:
        tablas = {"examen": {}, "nuevos": {}}
    vigilados = pg.vigilar(tablas, activos)
    desde = min(temporadas or ev.EXAMEN)
    ent = me.entradas(partidos, par)
    dias = {}
    for p in partidos:
        if p["season"] < desde or len(p["periodos"]) != 3:
            continue
        probs = me.probabilidades(me.partido(ent[p["id"]], ajustes["factores"]))
        fila = {"id": str(p["id"]), "inicio": p["fecha"] + "T18:00:00+00:00", "local": p["local"],
                "visita": p["visita"], "porteros": {"local": {"elegido": 0}, "visita": {"elegido": 0}},
                "combos": [[{"p": [probs[n] if len(probs[n]) == 3 else probs[n][0] for n in activos]}]]}
        salio = me.pasado(p)
        for c in pg.piernas_parlay(fila, activos, vigilados):
            c["pego"] = salio[c["mercado"]] == c["lado"]
            dias.setdefault(p["fecha"], []).append(c)
    armados = []
    for opciones in dias.values():
        x = parlay.elegir(opciones, pg.PISO_PARLAY)
        if x:
            prob = 1.0
            for c in x:
                prob *= c["p"]
            armados.append((prob, [(c["p"], c["pego"]) for c in x]))
    return renglon("NHL (goles por equipo, desde %d)" % desde, armados) + [
        "  Ojo: supone que se sabía el portero que inició, y los mercados activos se eligieron con estos años."]


def nba(raiz=RAIZ, dias_max=DIAS_NBA, hablar=print):
    from sports.nba import datos, picks, recomendar
    from sports.nba import modelo as m
    from sports.nba.posicion import por_posicion
    from sports.nba.proyeccion import PARAMETROS
    cfg_todo = util.cargar_config(raiz)
    cfg = dict(picks.CFG, **(cfg_todo.get("picks") or {}))
    cfg["simulaciones"] = 2000
    db = datos.abrir(raiz)
    hist = picks.historial(db, datos.hoy_nba(util.ahora_utc()))
    if not hist:
        return ["NBA: no hay tiros por jugador. Corre Cargar_historial.cmd."]
    nombres = dict(db.execute("SELECT id,nombre FROM jugadores"))
    posicion = por_posicion(hist, dict(db.execute("SELECT id,posicion FROM plantillas")))
    juegos = m.cargar(db)
    proyectado = {}
    for f in m.recorrer(juegos, PARAMETROS["modelo"], min(j["temp"] for j in juegos) + 1):
        proyectado[str(f["dia"])[:10], f["local"], f["visita"]] = m.predecir(f, PARAMETROS["mezcla"])
    partidos, presentes, por_equipo = {}, {}, {}
    for j, filas in hist.items():
        for f in filas:
            partidos.setdefault(f["dia"], set()).add((f["local"], f["visita"]))
            presentes.setdefault((f["dia"], f["eq"]), {})[j] = f
            por_equipo.setdefault(f["eq"], set()).add((f["dia"], f["pid"], j))
    por_equipo = {e: sorted(v) for e, v in por_equipo.items()}
    dias = sorted(partidos)[-dias_max:]
    armados, rivales = {"alta": [], "oportunidad": []}, {}
    for num, dia in enumerate(dias):
        if num % 10 == 0:
            hablar("  NBA: jornada %d de %d..." % (num + 1, len(dias)))
        antes = {j: [f for f in filas if f["dia"] < dia] for j, filas in hist.items()}
        antes = {j: f for j, f in antes.items() if f}
        if num % 7 == 0 or not rivales:
            rivales = picks.factores_rival(antes, cfg["previo_rival"])
        filas_dia, reales = [], {}
        for local, visita in sorted(partidos[dia]):
            prevision = proyectado.get((dia, local, visita))
            if not prevision:
                continue
            margen, total = prevision
            plantillas, bajas = {}, {}
            for eq in (local, visita):
                previos = [x for x in por_equipo.get(eq, []) if x[0] < dia]
                ultimos = sorted({(d, p) for d, p, _ in previos})[-10:]
                vistos = {j for d, p, j in previos if (d, p) in set(ultimos) and antes[j][-1]["eq"] == eq}
                hoy = presentes.get((dia, eq), {})
                plantillas[eq] = {j: nombres.get(j, str(j)) for j in vistos | (set(hoy) & set(antes))}
                bajas[eq] = [{"jugador": plantillas[eq][j], "estado": "Out"} for j in plantillas[eq] if j not in hoy]
                for j, f in hoy.items():
                    reales[eq, nombres.get(j, str(j))] = f
            if not all(plantillas.values()):
                continue
            x = picks.partido(Plantel(date.fromisoformat(dia), plantillas), antes, rivales, local, visita, bajas,
                              margen, cfg, {}, puntos=((total + margen) / 2, (total - margen) / 2))
            ids = {(eq, n): j for eq in plantillas for j, n in plantillas[eq].items()}
            for c in x["lista"]:
                rival = visita if c["equipo"] == local else local
                pos = posicion(rival, ids.get((c["equipo"], c["jugador"])), c["mercado"], dia)
                if pos is not None:
                    c["rival_pos"] = int(round(100 * pos))
            filas_dia.append({"local": local, "visita": visita, "estado": "pre", "picks": x,
                              "duela": {"margen": margen}})
        for tipo, combinada in recomendar.parlays(filas_dia, cfg=cfg_todo.get("recomendar")).items():
            marcadas = []
            for c in combinada["piernas"]:
                f = reales.get((c["equipo"], c["jugador"]))
                if not f:
                    continue  # no jugó: la casa anula esa selección
                vino = sum(f[s] for s in picks.MERCADOS[c["mercado"]])
                marcadas.append((c["p"], vino > c["linea"] if c["lado"] == "más" else vino < c["linea"]))
            if marcadas:
                prob = 1.0
                for p, _ in marcadas:
                    prob *= p
                armados[tipo].append((prob, marcadas))
    return (renglon("NBA alta probabilidad (%d jornadas desde %s)" % (len(dias), dias[0]), armados["alta"])
            + renglon("NBA oportunidad", armados["oportunidad"])
            + ["  Ojo: líneas estimadas y supone que las bajas se sabían antes."])


def main():
    print("Calculando... la NBA puede tardar varios minutos. No cierres la ventana.", flush=True)
    sale = ["Prueba de parlays, " + date.today().isoformat(), ""]
    for nombre, prueba in (("NHL", nhl), ("NBA", nba)):
        try:
            sale += prueba() + [""]
        except Exception as e:  # que falle una no quita la otra
            sale += ["%s: no se pudo probar (%s: %s)" % (nombre, type(e).__name__, str(e)[:200]), ""]
        print("%s listo." % nombre, flush=True)
    texto = "\n".join(sale)
    ruta = RAIZ / "datos" / "resultado_parlays.txt"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    print("\n" + texto + "\nGuardado en datos\\resultado_parlays.txt. Manda ese archivo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
