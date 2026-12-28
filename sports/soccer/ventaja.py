"""Soccer S9: califica las fotos guardadas antes de cada partido, aprende y mide si hay ventaja. Sin internet.

Califica la ÚLTIMA foto anterior al inicio contra el historial (90 minutos). Corrige un mercado solo con suficientes
casos y fechas y si, ajustada con la primera mitad, mejora en la segunda (intervalo del 90% arriba de cero).
"Ventaja": apuesta simulada de 1 unidad donde Duela decía que la línea publicada pagaba de más; validada solo con 200
apuestas y ganancia demostrada en la segunda mitad. No hay líneas de esquinas ni de tarjetas: ahí no se puede medir.
"""
import json
import math
from datetime import datetime, timedelta
from pathlib import Path

from core import util
from sports.nfl.recolector import fecha as leer_fecha
from sports.soccer import (esquinas as q, evaluar as ev, evaluar_mercados as em, historial, mercados as s,
                           modelo as m, recolector as r)

AJUSTES = {"aprender_casos": 200, "aprender_fechas": 15, "margen_momio": 0.05}  # config.json, apartado "soccer"
APUESTAS_MIN = 200
TOPE = 0.5             # la corrección nunca mueve más que esto (en escala logística)
MINUTOS_CIERRE = 180   # la línea de cierre vale si se vio así de cerca del inicio
PARA_SEPARAR = 20      # partidos mínimos para comparar los de proyección alta con los de baja
AQUI = Path(__file__)


def corregir(p, d):
    if not d or not 0 < p < 1:
        return p
    return 1 / (1 + math.exp(-(math.log(p / (1 - p)) + d)))


def desplazamiento(casos):
    """casos = [(fecha, p, salió)]. Cuánto hay que mover p para que cuadre con lo que pasó."""
    d = 0.0
    for _ in range(8):
        g = h = 0.0
        for _, p, y in casos:
            p = corregir(min(max(p, 1e-4), 1 - 1e-4), d)
            g, h = g + y - p, h + p * (1 - p)
        d = max(-TOPE, min(TOPE, d + g / (h + 1)))
    return d


def _por_semana(filas):
    return [{"fecha": f} for f in filas]


def aprender(casos_por_mercado, conf):
    """{mercado: d} solo de los que demuestran mejorar en partidos que no se usaron para calcularlo."""
    salida = {}
    for mercado, casos in casos_por_mercado.items():
        fechas = sorted({c[0] for c in casos})
        if len(casos) < conf["aprender_casos"] or len(fechas) < conf["aprender_fechas"]:
            continue
        mitad = fechas[len(fechas) // 2]
        d = desplazamiento([c for c in casos if c[0] < mitad])
        despues = [c for c in casos if c[0] >= mitad]
        mejora = [ev.perdida(p, y) - ev.perdida(corregir(p, d), y) for _, p, y in despues]
        if ev.intervalo(_por_semana(c[0] for c in despues), mejora)[0] > 0:
            salida[mercado] = round(desplazamiento(casos), 3)
    return salida


def compuerta(apuestas):
    """apuestas = [(fecha, ganancia)] en orden de fecha."""
    if len(apuestas) < APUESTAS_MIN:
        return "en sombra"
    a, b = apuestas[:len(apuestas) // 2], apuestas[len(apuestas) // 2:]
    bajo = ev.intervalo(_por_semana(f for f, _ in b), [g for _, g in b])[0]
    return "validada" if sum(g for _, g in a) > 0 and bajo > 0 else "no pasa"


def decimal(americano):
    if not americano:
        return None
    return 1 + (americano / 100 if americano > 0 else 100 / -americano)


def sin_margen(momios, i):
    inversos = [1 / x for x in momios]
    return inversos[i] / sum(inversos)


def opciones(linea, mat):
    """{(tipo, opción): (momio, momios del mercado, línea, gana, se devuelve)} de lo que la línea publicada permite.
    'gana' y 'devuelve' son probabilidades de Duela. Las líneas de cuarto (2.25) se saltan."""
    salida, dif = {}, s.margen(mat)
    ml = [decimal(linea[c]) for c in ("ml_local", "ml_empate", "ml_visita")]
    gana, empata = s.handicap(dif, 0)
    if all(ml):
        for i, p in enumerate((gana, empata, 1 - gana - empata)):
            salida["Ganador", i] = (ml[i], ml, None, p, 0.0)
    total, momios = linea["total"], [decimal(linea[c]) for c in ("precio_over", "precio_under")]
    if total is not None and not (2 * total) % 1 and all(momios):
        n = len(mat)
        mas = sum(mat[i][j] for i in range(n) for j in range(n) if i + j > total)
        igual = sum(mat[i][j] for i in range(n) for j in range(n) if i + j == total)
        for i, p in enumerate((mas, 1 - mas - igual)):
            salida["Total", i] = (momios[i], momios, total, p, igual)
    h = linea["handicap_local"]
    momios = [decimal(linea[c]) for c in ("precio_handicap_local", "precio_handicap_visita")]
    if h is not None and not (2 * h) % 1 and all(momios):
        local, igual = s.handicap(dif, h)
        for i, p in enumerate((local, 1 - local - igual)):
            salida["Hándicap", i] = (momios[i], momios, h, p, igual)
    return salida


def ganancia(tipo, i, linea, momio, a, b):
    """Lo que habría dejado 1 unidad: momio-1, 0 si se devuelve, -1 si se pierde."""
    if tipo == "Ganador":
        return momio - 1 if em.cual(a, b) == i else -1.0
    x = a + b - linea if tipo == "Total" else a - b + linea
    if x == 0:
        return 0.0
    return momio - 1 if (x > 0) == (i == 0) else -1.0


def _lineas(live, pid, hasta):
    """Última línea completa vista hasta ese momento, o None."""
    fila = live.execute("SELECT visto,%s FROM lineas WHERE partido=? AND visto<=? ORDER BY visto DESC LIMIT 1"
                        % ",".join(r.CAMPOS), (pid, hasta)).fetchone()
    return dict(zip(("visto",) + r.CAMPOS, fila)) if fila else None


def _ultima_foto(live, pid, inicio):
    for visto, datos in live.execute("SELECT visto,datos FROM fotos WHERE partido=? ORDER BY visto DESC", (pid,)):
        if datetime.fromisoformat(visto) < inicio:
            return visto, json.loads(datos)
    return None


def _movimientos(live, pid, inicio, par, liga, margen):
    """{tipo: [puntos]}: desde la PRIMERA foto con línea hasta la línea final. Positivo = se movió hacia Duela."""
    revisado = live.execute("SELECT visto_antes FROM partidos WHERE id=?", (pid,)).fetchone()[0]
    cierre = _lineas(live, pid, inicio.isoformat(timespec="seconds"))
    if not revisado or not cierre or not (
            0 <= (inicio - datetime.fromisoformat(revisado)).total_seconds() <= MINUTOS_CIERRE * 60):
        return {}
    for visto, datos in live.execute("SELECT visto,datos FROM fotos WHERE partido=? ORDER BY visto", (pid,)):
        linea = datetime.fromisoformat(visto) < inicio and _lineas(live, pid, visto)
        if not linea:
            continue
        f, sale = json.loads(datos), {}
        rho = f.get("rho", par["goles"]["ligas"].get(liga, {}).get("modelo", {}).get("rho", 0.0))
        mat = m.matriz(*f["goles"], rho)
        finales = opciones(cierre, mat)
        for (tipo, i), (momio, todos, valor, gana, devuelve) in opciones(linea, mat).items():
            if gana * momio + devuelve - 1 >= margen and (tipo, i) in finales and finales[tipo, i][2] == valor:
                sale.setdefault(tipo, []).append(sin_margen(finales[tipo, i][1], i) - sin_margen(todos, i))
        return sale
    return {}


def _real(hist, liga, inicio, local, visita):
    """El partido ya jugado en el historial (la fecha local puede diferir un día de la de UTC)."""
    dias = [(inicio.date() + timedelta(days=d)).isoformat() for d in (-1, 0, 1)]
    cur = hist.execute("SELECT fecha,goles_local,goles_visita,ht_local,ht_visita,esquinas_local,esquinas_visita,"
                       "amarillas_local,rojas_local,amarillas_visita,rojas_visita FROM partidos WHERE liga=? AND "
                       "local=? AND visita=? AND fecha IN (?,?,?) AND goles_local IS NOT NULL",
                       (liga, local, visita, *dias))
    fila = cur.fetchone()
    return dict(zip([c[0] for c in cur.description], fila)) if fila else None


def _lineas_de_conteo(casos, prefijo, pred, lados, totales, equipos):
    """pred = {'total': {línea: p}, 'local': ..., 'visita': ...}; lados = (real local, real visita)."""
    for t in totales:
        casos.setdefault("%stotal %.1f" % (prefijo, t), []).append((pred["_fecha"], pred["total"][t], sum(lados) > t))
    for t in equipos:
        for lado, real in zip(("local", "visita"), lados):
            casos.setdefault("%sequipo %.1f" % (prefijo, t), []).append((pred["_fecha"], pred[lado][t], real > t))


def _jugaron(hist, liga, inicio, local, visita):
    """{player_id: fila} de quienes jugaron, o None si todavía no hay datos de jugadores de ese partido."""
    dias = [(inicio.date() + timedelta(days=d)).isoformat() for d in (-1, 0, 1)]
    cur = hist.execute("SELECT player_id,minutos,goles,asistencias,tiros,puerta,faltas,recibidas,amarillas,rojas,"
                       "atajadas FROM jugadores WHERE liga=? AND local=? AND visita=? AND fecha IN (?,?,?)",
                       (liga, local, visita, *dias))
    columnas = [c[0] for c in cur.description]
    filas = [dict(zip(columnas, f)) for f in cur]
    return {f["player_id"]: f for f in filas if (f["minutos"] or 0) > 0} if filas else None


def _de_jugador(fila, stat):
    partes = {"gol_asis": ("goles", "asistencias"), "tarjeta": ("amarillas", "rojas")}.get(stat, (stat,))
    valores = [fila.get(c) for c in partes]
    return None if None in valores else sum(valores)


def calificar_candidatos(live, hist):
    """S8: califica la última foto de candidatos anterior al inicio. Quien no jugó no cuenta."""
    res = {"fotografiados": 0, "partidos": 0, "anulados": 0, "sin_jugadores": 0, "grupos": {}}
    if not live.execute("SELECT 1 FROM sqlite_master WHERE name='fotos_candidatos'").fetchone():
        return res
    casos = {}
    for pid, liga, texto, local, visita in live.execute(
            "SELECT id,liga,inicio,local,visita FROM partidos WHERE id IN (SELECT partido FROM fotos_candidatos)"
            ).fetchall():
        inicio = leer_fecha(texto)
        if not inicio:
            continue
        foto = next((json.loads(datos) for visto, datos in live.execute(
            "SELECT visto,datos FROM fotos_candidatos WHERE partido=? ORDER BY visto DESC", (pid,))
            if datetime.fromisoformat(visto) < inicio), None)
        if not foto or not any(foto.values()):
            continue
        res["fotografiados"] += 1
        juego = _real(hist, liga, inicio, local, visita)
        if not juego:
            continue
        res["partidos"] += 1
        for c in foto["equipos"]:
            raiz_ = "goles" if c["que"] == "goles" else "esquinas"
            a, b = juego[raiz_ + "_local"], juego[raiz_ + "_visita"]
            if a is None or b is None:
                continue
            real = {"total": a + b, "local": a, "visita": b}[c["quien"]]   # líneas con .5: no hay empate
            casos.setdefault(raiz_, []).append((c["p"], (real > c["linea"]) == (c["lado"] == "mas")))
        jugaron = _jugaron(hist, liga, inicio, local, visita)
        if jugaron is None:
            res["sin_jugadores"] += bool(foto["jugadores"] or foto["anotadores"])
            continue
        for grupo, lista in (("jugador", foto["jugadores"]), ("anotador", foto["anotadores"])):
            for c in lista:
                fila = jugaron.get(c["id"])
                if not fila:
                    res["anulados"] += 1
                    continue
                real = _de_jugador(fila, c.get("stat", "goles"))
                if real is None:
                    continue
                clave = "anotador" if grupo == "anotador" else "jugador " + c["stat"]
                casos.setdefault(clave, []).append((c["p"], real > c.get("linea", 0.5)))
    res["grupos"] = {k: {"n": len(v), "dicho": round(100 * sum(p for p, _ in v) / len(v), 1),
                         "paso": round(100 * sum(y for _, y in v) / len(v), 1)} for k, v in sorted(casos.items())}
    return res


def medir(raiz, par=None):
    """(resumen para la página, {mercado: corrección activa})."""
    cfg = util.leer_json(Path(raiz) / "config.json", {}) or {}
    conf = dict(AJUSTES, **{k: v for k, v in (cfg.get("soccer") or {}).items() if k in AJUSTES})
    par = par or {n: util.leer_json(AQUI.with_name(f), {"ligas": {}}) for n, f in
                  (("goles", "parametros.json"), ("esq", "parametros_esquinas.json"),
                   ("mk", "parametros_mercados.json"))}
    live, hist = r.abrir(raiz), historial.abrir(raiz)
    casos, apuestas, proyecciones, movidas = {}, {}, {}, {}
    fotografiados = partidos = 0
    try:
        if not live.execute("SELECT 1 FROM sqlite_master WHERE name='fotos'").fetchone():
            filas = []
        else:
            filas = live.execute("SELECT id,liga,inicio,local,visita FROM partidos WHERE id IN "
                                 "(SELECT partido FROM fotos) ORDER BY inicio").fetchall()
        for pid, liga, texto, local, visita in filas:
            inicio = leer_fecha(texto)
            foto = inicio and _ultima_foto(live, pid, inicio)
            if not foto:
                continue
            fotografiados += 1
            juego = _real(hist, liga, inicio, local, visita)
            if not juego:
                continue
            partidos += 1
            visto, f = foto
            dia, a, b = juego["fecha"], juego["goles_local"], juego["goles_visita"]
            rho = f.get("rho", par["goles"]["ligas"].get(liga, {}).get("modelo", {}).get("rho", 0.0))
            mat = m.matriz(*f["goles"], rho)
            pred = dict(m.mercados(mat), _fecha=dia)
            _lineas_de_conteo(casos, "", pred, (a, b), m.LINEAS_TOTAL, m.LINEAS_EQUIPO)
            res = s.resultado(mat)
            i = res["tres"].index(max(res["tres"]))  # tres vías: se mide la opción más probable, no se corrige
            casos.setdefault("tres", []).append((dia, res["tres"][i], em.cual(a, b) == i))
            casos.setdefault("ambos", []).append((dia, res["ambos"], a > 0 and b > 0))
            proyecciones.setdefault((liga, "goles"), []).append((sum(f["goles"]), a + b))

            esq, pe = (juego["esquinas_local"], juego["esquinas_visita"]), par["esq"]["ligas"].get(liga)
            if f.get("esq") and pe and None not in esq:
                pred = dict(em_conteo(f["esq"], pe["r_equipo"], pe["r_total"], q.LINEAS_TOTAL, q.LINEAS_EQUIPO),
                            _fecha=dia)
                _lineas_de_conteo(casos, "esq ", pred, esq, q.LINEAS_TOTAL, q.LINEAS_EQUIPO)
                proyecciones.setdefault((liga, "esquinas"), []).append((sum(f["esq"]), sum(esq)))

            tarjetas = [juego[c] for c in ("amarillas_local", "rojas_local", "amarillas_visita", "rojas_visita")]
            pt = par["mk"].get("ligas", {}).get("tj", {}).get(liga)
            if f.get("tj") and pt and None not in tarjetas:
                pred = dict(em_conteo(f["tj"], pt["r_equipo"], pt["r_total"], s.TARJETAS_TOTAL, s.TARJETAS_EQUIPO),
                            _fecha=dia)
                _lineas_de_conteo(casos, "tj ", pred, (sum(tarjetas[:2]), sum(tarjetas[2:])), s.TARJETAS_TOTAL,
                                  s.TARJETAS_EQUIPO)

            if juego["ht_local"] is not None and juego["ht_visita"] is not None:
                for mitad, x, y in (("1t", juego["ht_local"], juego["ht_visita"]),
                                    ("2t", a - juego["ht_local"], b - juego["ht_visita"])):
                    if not f.get(mitad):
                        continue
                    rm = par["mk"].get("ligas", {}).get(mitad, {}).get(liga, {}).get("modelo", {}).get("rho", 0.0)
                    pred = em.pred_mitad(*f[mitad], rm)
                    i = pred["tres"].index(max(pred["tres"]))
                    casos.setdefault(mitad + " tres", []).append((dia, pred["tres"][i], em.cual(x, y) == i))
                    for t in (0.5, 1.5, 2.5):
                        casos.setdefault("%s total %.1f" % (mitad, t), []).append((dia, pred["total"][t], x + y > t))

            linea = _lineas(live, pid, visto)
            if not linea:
                continue
            for (tipo, i), (momio, todos, valor, gana, devuelve) in opciones(linea, mat).items():
                if gana * momio + devuelve - 1 < conf["margen_momio"]:
                    continue
                apuestas.setdefault(tipo, []).append((dia, ganancia(tipo, i, valor, momio, a, b)))
            for tipo, x in _movimientos(live, pid, inicio, par, liga, conf["margen_momio"]).items():
                movidas.setdefault(tipo, []).extend(x)
        candidatos = calificar_candidatos(live, hist)
    finally:
        hist.close()
        live.close()

    def grupo(v):
        return {"n": len(v), "dicho": round(100 * sum(x[1] for x in v) / len(v), 1),
                "paso": round(100 * sum(x[2] for x in v) / len(v), 1)}

    def apostado(tipo, v):
        v = sorted(v, key=lambda x: x[0])
        movs = movidas.get(tipo, [])
        return {"n": len(v), "retorno": round(100 * sum(x[1] for x in v) / len(v), 1),
                "cierre": round(100 * sum(movs) / len(movs), 1) if movs else None, "con_cierre": len(movs),
                "estado": compuerta([(x[0], x[1]) for x in v])}

    def media(v):
        return round(sum(v) / len(v), 2)

    ligas = {}
    for (liga, que), v in proyecciones.items():
        x = {"n": len(v), "esperado": media([e for e, _ in v]), "real": media([y for _, y in v])}
        if len(v) >= PARA_SEPARAR:  # ¿en los partidos donde esperaba más, pasó más?
            orden = sorted(v)
            bajos, altos = orden[:len(v) // 2], orden[-(len(v) // 2):]
            x.update(bajos=[media([e for e, _ in bajos]), media([y for _, y in bajos])],
                     altos=[media([e for e, _ in altos]), media([y for _, y in altos])])
        ligas.setdefault(liga, {})[que] = x

    for v in casos.values():
        v.sort(key=lambda x: x[0])
    # solo se corrige lo que la página usa: líneas de goles, esquinas y tarjetas del partido
    activas = aprender({k: v for k, v in casos.items()
                        if not k.startswith(("1t ", "2t ")) and k not in ("tres", "ambos")}, conf)
    return ({"candidatos": candidatos, "partidos": partidos, "fotografiados": fotografiados, "minimo": APUESTAS_MIN,
             "mercados": {k: grupo(v) for k, v in casos.items()},
             "apuestas": {k: apostado(k, v) for k, v in apuestas.items()}, "ligas": ligas,
             "correcciones": activas, "casos_min": conf["aprender_casos"],
             "fechas_min": conf["aprender_fechas"]}, activas)


def em_conteo(esperados, r_equipo, r_total, totales, equipos):
    """Probabilidades de 'más de' para un conteo (esquinas o tarjetas)."""
    x, y = esperados
    total, local, visita = q.distribucion(x + y, r_total), q.distribucion(x, r_equipo), q.distribucion(y, r_equipo)
    return {"total": {t: q.linea(total, t)[0] for t in totales},
            "local": {t: q.linea(local, t)[0] for t in equipos},
            "visita": {t: q.linea(visita, t)[0] for t in equipos}}
