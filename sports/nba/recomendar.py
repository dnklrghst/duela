"""Recomendaciones: por partido, una opción por sección con sus argumentos; y las 5 mejores de la jornada.

La base es la línea del mercado (se equivoca menos que Duela) y la proyección solo la mueve un poco. Los argumentos
salen de datos ya calculados; si un dato falta, no se menciona. Los que en la prueba del 28-dic-2026 salieron NO SUMA
(ataque propio y mejor equipo en la temporada) no pesan: van aparte en "datos". No demuestra ventaja contra las casas: por eso cada
recomendación se guarda antes del partido y se califica.
"""
import json
from datetime import datetime
from math import erf, floor, sqrt
from pathlib import Path

from sports.nba.aprendizaje import PARTES
from sports.nba.proyeccion import clave

CFG = {"peso_duela": 0.3, "sigma_total": 19.0, "sigma_margen": 14.0, "sigma_equipo": 12.0,
       "z_alta": 1.1, "z_oportunidad": 0.4, "margen_momio": 0.05,
       # cuánto se aleja como máximo una línea alterna de la principal (las casas no ofrecen líneas muy lejanas)
       "alt_total": 6.0, "alt_spread": 6.0, "alt_equipo": 2.5, "alt_periodo": 4.0,
       # recomendaciones de jugador: (probabilidad mínima para seguir siendo de su sección, máxima para que pague algo).
       # 0.83 es momio ~1.08 en alta y 0.70 es ~1.34 en oportunidad; hacia arriba no hay tope de momio.
       "ventana_alta": (0.70, 0.83), "ventana_oportunidad": (0.55, 0.70),
       "peso_prob": 0.5}  # menor que 1: el contexto puede ganarle a unos puntos de probabilidad
SECCIONES = ("total", "spread", "equipo", "periodo", "alta", "oportunidad")
# (nombre en la proyección, lista, parte del partido, cuartos que abarca)
TRAMOS = (("1ª mitad", "mitades", 0.5, (0, 1)), ("1C", "cuartos", 0.25, (0,)))

ESQUEMA = """
CREATE TABLE IF NOT EXISTS recomendaciones(partido TEXT, creado TEXT, datos TEXT, PRIMARY KEY(partido, creado));
CREATE TRIGGER IF NOT EXISTS recom_fijas BEFORE UPDATE ON recomendaciones
BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS recom_completas BEFORE DELETE ON recomendaciones
BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""

NOMBRE = {"pts": "puntos", "reb": "rebotes", "ast": "asistencias", "tri": "triples", "pra": "pts+reb+ast",
          "pr": "pts+reb", "pa": "pts+ast", "ra": "reb+ast"}


def _fi(z):
    return 0.5 * (1 + erf(z / sqrt(2)))


def _media_linea(x):
    """La línea .5 más cercana."""
    return floor(x) + 0.5


def _lugar(fila, equipo, dato):
    return (((fila.get("equipos") or {}).get(equipo) or {}).get("lugar") or {}).get(dato)


def _seguidas(fila, equipo):
    d = (fila.get("descanso") or {}).get(equipo)
    return bool(d) and not d.get("libres", 1)


def _decidir(factores, desempate=1):
    """factores: [(signo, peso, texto)]. Devuelve (signo elegido, a favor, en contra, fuerza).
    desempate: lado que se usa si no hay ningún argumento."""
    suma = sum(s * w for s, w, _ in factores)
    if not suma:
        suma = next((s for s, _, _ in factores if s), desempate) * 0.01
    lado = 1 if suma > 0 else -1
    favor = [t for s, _, t in factores if s == lado]
    contra = [t for s, _, t in factores if s == -lado]
    return lado, favor, contra, abs(suma)


def _etiqueta(fuerza, favor):
    return "fuerte" if fuerza >= 2.5 and len(favor) >= 2 else "media" if fuerza >= 1.2 else "floja"


def _cerca(L, principal, maximo):
    """La línea .5 más parecida a L sin alejarse de la principal más de lo que ofrece una casa."""
    if principal is None:
        return L
    return _media_linea(min(max(L, principal - maximo), principal + maximo - 0.5))


def _opciones(centro, sigma, lado, cfg, principal=None, maximo=0):
    """Líneas "más/menos" alrededor del centro para las dos secciones."""
    salida = {}
    for seccion, z in (("alta", cfg["z_alta"]), ("oportunidad", cfg["z_oportunidad"])):
        L = _cerca(_media_linea(centro - lado * z * sigma), principal, maximo)
        p = _fi(lado * (centro - L) / sigma)
        salida[seccion] = {"linea": L, "p": round(p, 3), "momio_min": round((1 + cfg["margen_momio"]) / p, 2)}
    return salida


def _centro(duela, linea, cfg):
    return duela if linea is None else linea + cfg["peso_duela"] * (duela - linea)


def _proyeccion(factores, duela, linea, umbral, texto):
    """El desacuerdo entre Duela y la línea cuenta como un argumento más."""
    if linea is None:
        return
    dif = duela - linea
    if abs(dif) >= umbral / 4:
        factores.append((1 if dif > 0 else -1, 1.5 if abs(dif) >= umbral else 0.5, texto))


def total(fila, cfg):
    d, l, v = fila["duela"], fila["local"], fila["visita"]
    linea = (fila.get("linea") or {}).get("total")
    f = []
    _proyeccion(f, d["total"], linea, 4, "Duela proyecta %.0f puntos y la línea está en %s" % (d["total"], linea))
    if d.get("total_sin_bajas") is not None and abs(d["total"] - d["total_sin_bajas"]) >= 1.5:
        cambio = d["total"] - d["total_sin_bajas"]
        f.append((1 if cambio > 0 else -1, 1, "Las bajas mueven el total %+.1f puntos" % cambio))
    for dato, texto_mas, texto_menos in (("ritmo", "los dos juegan rápido", "los dos juegan lento"),
                                         ("defensa", "las dos defensas son flojas", "las dos defensas son fuertes")):
        a, b = _lugar(fila, l, dato), _lugar(fila, v, dato)
        if not a or not b:
            continue
        nombre = "en ritmo" if dato == "ritmo" else "en defensa"
        cola = " (lugares %d y %d %s)" % (a, b, nombre)
        # ritmo: lugar 1 = el más rápido. defensa: lugar 1 = la mejor.
        sube = (a <= 10 and b <= 10) if dato == "ritmo" else (a >= 21 and b >= 21)
        baja = (a >= 21 and b >= 21) if dato == "ritmo" else (a <= 10 and b <= 10)
        if sube:
            f.append((1, 1, texto_mas.capitalize() + cola))
        elif baja:
            f.append((-1, 1, texto_menos.capitalize() + cola))
    lado, favor, contra, fuerza = _decidir(f)
    return [dict(o, seccion=s, tipo="total", lado="más" if lado > 0 else "menos",
                 texto="Total %s de %s" % ("más" if lado > 0 else "menos", o["linea"]),
                 favor=favor, contra=contra, fuerza=round(fuerza, 2), nivel=_etiqueta(fuerza, favor))
            for s, o in _opciones(_centro(d["total"], linea, cfg), cfg["sigma_total"], lado, cfg, linea, cfg["alt_total"]).items()]


def spread(fila, cfg):
    d, l, v = fila["duela"], fila["local"], fila["visita"]
    linea = fila.get("mercado_margen")   # ventaja del local según la línea
    f = []
    if linea is not None:
        dif = d["margen"] - linea
        _proyeccion(f, d["margen"], linea, 3,
                    "Duela ve a %s %.1f puntos mejor de lo que dice la línea" % (l if dif > 0 else v, abs(dif)))
    if d.get("margen_sin_bajas") is not None and abs(d["margen"] - d["margen_sin_bajas"]) >= 2:
        cambio = d["margen"] - d["margen_sin_bajas"]
        f.append((1 if cambio > 0 else -1, 1, "Las bajas favorecen a %s por %.1f puntos"
                  % (l if cambio > 0 else v, abs(cambio))))
    if _seguidas(fila, l) != _seguidas(fila, v):
        cansado = l if _seguidas(fila, l) else v
        f.append((-1 if cansado == l else 1, 1, "%s juega noches seguidas" % cansado))
    datos = []
    neto = {}
    for eq in (l, v):
        e = (fila.get("equipos") or {}).get(eq) or {}
        if e.get("ataque") is not None and e.get("defensa") is not None:
            neto[eq] = e["ataque"] - e["defensa"]
    if len(neto) == 2 and abs(neto[l] - neto[v]) >= 4:
        mejor = l if neto[l] > neto[v] else v
        datos.append("%s ha sido bastante mejor en la temporada (%+.1f contra %+.1f por cada 100 posesiones)"
                     % (mejor, neto[mejor], neto[v if mejor == l else l]))
    lado, favor, contra, fuerza = _decidir(f, 1 if d["margen"] >= (linea or 0) else -1)
    equipo = l if lado > 0 else v
    centro = lado * _centro(d["margen"], linea, cfg)   # margen esperado del equipo elegido
    salida = []
    for s, z in (("alta", cfg["z_alta"]), ("oportunidad", cfg["z_oportunidad"])):
        h = _media_linea(-(centro - z * cfg["sigma_margen"]))
        if linea is not None:
            h = _cerca(h, -lado * linea, cfg["alt_spread"])
        p = _fi((centro + h) / cfg["sigma_margen"])
        salida.append({"seccion": s, "tipo": "spread", "equipo": equipo, "linea": h, "p": round(p, 3),
                       "momio_min": round((1 + cfg["margen_momio"]) / p, 2), "texto": "%s %+.1f" % (equipo, h),
                       "favor": favor, "contra": contra, "datos": datos, "fuerza": round(fuerza, 2),
                       "nivel": _etiqueta(fuerza, favor)})
    return salida


def equipos(fila, cfg):
    d, l, v = fila["duela"], fila["local"], fila["visita"]
    t, m = (fila.get("linea") or {}).get("total"), fila.get("mercado_margen")
    salida = []
    for eq, rival, pts, signo in ((l, v, d["local"], 1), (v, l, d["visita"], -1)):
        linea = None if t is None or m is None else (t + signo * m) / 2
        f, datos = [], []
        if linea is not None:
            _proyeccion(f, pts, linea, 3, "Duela le proyecta %.0f y la línea del partido le da %.0f" % (pts, linea))
        for equipo, dato, texto_mas, texto_menos in (
                (rival, "defensa", "%s defiende mal (lugar %d)", "%s defiende bien (lugar %d)"),
                (eq, "ataque", "%s ataca bien (lugar %d)", "%s ataca poco (lugar %d)")):
            n = _lugar(fila, equipo, dato)
            if not n:
                continue
            bueno, malo = (n >= 21, n <= 10) if dato == "defensa" else (n <= 10, n >= 21)
            if not (bueno or malo):
                continue
            texto = (texto_mas if bueno else texto_menos) % (equipo, n)
            if dato == "ataque":
                datos.append(texto)
            else:
                f.append((1 if bueno else -1, 1, texto))
        if _seguidas(fila, eq):
            f.append((-1, 0.5, "%s juega noches seguidas" % eq))
        lado, favor, contra, fuerza = _decidir(f, 1 if linea is None or pts >= linea else -1)
        for s, o in _opciones(_centro(pts, linea, cfg), cfg["sigma_equipo"], lado, cfg, linea, cfg["alt_equipo"]).items():
            salida.append(dict(o, seccion=s, tipo="equipo", equipo=eq, lado="más" if lado > 0 else "menos",
                               texto="%s %s de %s puntos" % (eq, "más" if lado > 0 else "menos", o["linea"]),
                               favor=favor, contra=contra, datos=datos, fuerza=round(fuerza, 2), nivel=_etiqueta(fuerza, favor)))
    return salida


def _desviaciones(cuartos):
    """(desviación del margen, del total) de un tramo, con la variación medida por cuarto."""
    try:
        cov = json.loads((Path(__file__).parent / "parametros_cuartos.json").read_text(encoding="utf-8"))["cov"]
    except (OSError, ValueError, KeyError):
        cov = [[35.0 if i == j else 0.0 for j in range(8)] for i in range(8)]
    var = []
    for signo in (-1, 1):
        w = [1 if i in cuartos else signo if i - 4 in cuartos else 0 for i in range(8)]
        var.append(sum(w[i] * cov[i][j] * w[j] for i in range(8) for j in range(8)))
    return sqrt(var[0]), sqrt(var[1])


def periodos(fila, cfg):
    """Primera mitad y primer cuarto: ganador, spread y total. No hay línea guardada de estos mercados: la línea
    esperada de la casa se estima con la del partido completo."""
    d, l, v = fila["duela"], fila["local"], fila["visita"]
    tramos = d.get("tramos") or {}
    linea_m, linea_t = fila.get("mercado_margen"), (fila.get("linea") or {}).get("total")
    salida = []
    for clave_t, lista, parte, cuartos in TRAMOS:
        t = next((x for x in tramos.get(lista) or [] if x.get("t") == clave_t), None)
        if not t:
            continue
        nombre = "1er cuarto" if clave_t == "1C" else clave_t
        sd_m, sd_t = _desviaciones(cuartos)
        margen = t["margen"] + parte * (_centro(d["margen"], linea_m, cfg) - d["margen"])
        total_t = t["total"] + parte * (_centro(d["total"], linea_t, cfg) - d["total"])
        lado = 1 if margen > 0 else -1
        equipo = l if lado > 0 else v
        historia = []
        for eq in (equipo, v if lado > 0 else l):
            h = (tramos.get("historial") or {}).get(eq)
            if h:
                historia.append("%s esta temporada: %+.1f en %s" % (eq, sum(h["dif"][c] for c in cuartos), nombre))
        base = {"tipo": "periodo", "tramo": nombre, "favor": [], "contra": [], "fuerza": 0, "nivel": "floja"}

        def sumar(mercado, seccion, p, texto, datos, **mas):
            salida.append(dict(base, mercado=mercado, seccion=seccion, p=round(p, 3), datos=datos,
                               momio_min=round((1 + cfg["margen_momio"]) / p, 2),
                               texto="%s: %s" % (nombre, texto), **mas))

        # el empate devuelve la apuesta en "sin empate"
        gana, pierde = _fi((abs(margen) - 0.5) / sd_m), _fi((-abs(margen) - 0.5) / sd_m)
        sumar("ganador", "oportunidad", gana / (gana + pierde), "gana %s" % equipo,
              ["Duela lo ve arriba por %.1f" % abs(margen)] + historia, equipo=equipo)
        principal = _media_linea(-abs(margen))
        for seccion, z in (("oportunidad", 0.0), ("alta", cfg["z_alta"])):
            h = _cerca(_media_linea(-(abs(margen) - z * sd_m)), principal, cfg["alt_periodo"])
            sumar("spread", seccion, _fi((abs(margen) + h) / sd_m), "%s %+.1f" % (equipo, h), historia,
                  equipo=equipo, linea=h)
        base_t = _media_linea(total_t)
        real = None if linea_t is None else linea_t * parte
        mas = total_t >= (base_t if real is None else real)
        for seccion, z in (("oportunidad", 0.0), ("alta", cfg["z_alta"])):
            L = _cerca(_media_linea(total_t - (1 if mas else -1) * z * sd_t), base_t, cfg["alt_periodo"])
            sumar("total", seccion, _fi((1 if mas else -1) * (total_t - L) / sd_t),
                  "total %s de %s" % ("más" if mas else "menos", L),
                  ["Duela proyecta %.0f puntos" % t["total"]], lado="más" if mas else "menos", linea=L)
    return salida


def _pierna(juego, x, c=None):
    """Una selección de parlay, con lo necesario para calificarla después."""
    extra = {k: c[k] for k in ("jugador", "equipo", "mercado", "lado", "linea", "tramo", "subida") if k in c}
    return dict(extra, tipo=c.get("tipo", "jugador"), partido=juego, texto=x, p=c["p"], seccion=c["seccion"],
                momio_min=c["momio_min"])


def porque(c, jugador):
    """Dos a cuatro razones cortas de por qué esta selección está en el parlay."""
    salida = []
    k, n = (c.get("historial") or [0, 0])[:2]
    if n:
        salida.append("Cumplió esta línea en %d de sus últimos %d partidos." % (k, n))
    media = (((jugador or {}).get("curvas") or {}).get(c.get("mercado")) or {}).get("m")
    if media is not None:
        salida.append("Duela proyecta %.1f %s en ~%.0f minutos; la línea es %s." % (
            media, NOMBRE[c["mercado"]], jugador["min"], c["linea"]))
    if c.get("causa"):
        texto = c["causa"].replace("rival permite", "el rival permite")
        salida.append(texto[0].upper() + texto[1:] + ".")
    elif c.get("rival") and abs(c["rival"]) >= 4:
        salida.append("El rival permite %+d%% en esto frente al promedio." % c["rival"])
    if c.get("razon"):
        salida.append(c["razon"][0].upper() + c["razon"][1:] + ".")
    return salida[:4]


def opciones_linea(c, curva, ventana):
    """El mismo pick en todas sus líneas que pagan algo y siguen siendo de su sección (lista, puede ir vacía).
    Sin curva (no debería pasar) el pick queda igual."""
    if not curva:
        return [c]
    bajo, alto = ventana

    def pasa(linea):  # probabilidad de quedar arriba de la línea
        i = int(floor(linea)) - curva["k"]
        return 1.0 if i < 0 else curva["s"][i] / 1000 if i < len(curva["s"]) else 0.0

    def prob(linea):
        return pasa(linea) if c["lado"] == "más" else 1 - pasa(linea)

    correccion = c["p"] - prob(c["linea"])  # respeta la corrección aprendida de picks calificados
    paso = 1 if c["lado"] == "más" else -1
    linea, p, salida = c["linea"], c["p"], []
    while p >= bajo and linea > 0:
        if p <= alto:
            salida.append(c if linea == c["linea"] else con_linea(c, curva, linea, p))
        linea += paso
        siguiente = prob(linea) + correccion
        if siguiente >= p and (p <= 0 or p >= 1):
            break
        p = siguiente
    return salida


def con_linea(c, curva, linea, p):
    valores = [v for v in curva.get("u", []) if v != linea]
    k = sum((v > linea) == (c["lado"] == "más") for v in valores)
    n = len(valores)
    nuevo = dict(c, linea=linea, p=round(p, 3), momio_min=round((1 + CFG["margen_momio"]) / p, 2), historial=[k, n],
                 contradice=bool(n >= 8 and abs(k - n * p) > 2.0 * (n * p * (1 - p)) ** 0.5))
    if c.get("necesita_min") is not None:
        nuevo["necesita_min"] = round(c["necesita_min"] * (int(linea) + 1) / (int(c["linea"]) + 1))
    return nuevo


def candidatos_reco(fila, picks, seccion, cfg):
    """[(puntaje, pick, a favor, en contra)] de una sección: compiten todas las líneas que pagan algo, y decide
    el contexto junto con la probabilidad."""
    minutos = {j["jugador"]: j["min"] for j in picks.get("jugadores", [])}
    curvas = {(j["jugador"], k): v for j in picks.get("jugadores", []) for k, v in j.get("curvas", {}).items()}
    bajo, alto = cfg["ventana_" + seccion]
    margen = (fila.get("duela") or {}).get("margen", 0)
    salida = []
    for c in picks.get("lista", []):
        if c["seccion"] != seccion:
            continue
        curva = curvas.get((c["jugador"], c["mercado"]))
        for x in opciones_linea(c, curva, (bajo, alto)):
            puntaje, favor, contra, datos = evaluar_jugador(x, minutos.get(x["jugador"]), margen)
            if curva:
                puntaje -= (1 - cfg["peso_prob"]) * (x["p"] - (bajo + alto) / 2)
            salida.append((puntaje, x, favor, contra, datos))
    return salida


def parlays(filas, piernas=4, cfg=None):
    """Un parlay de alta probabilidad y uno de oportunidad con lo mejor de la jornada. Reparte entre partidos: las
    selecciones de un mismo partido dependen entre sí."""
    cfg = dict(CFG, **(cfg or {}))
    salida = {}
    for seccion in ("alta", "oportunidad"):
        todas = []
        for fila in filas:
            if fila.get("estado", "pre") != "pre":
                continue
            juego = "%s @ %s" % (fila.get("visita"), fila.get("local"))
            for puntaje, c, *_ in candidatos_reco(fila, fila.get("picks") or {}, seccion, cfg):
                if c.get("calidad") == "C" or c.get("contradice"):
                    continue
                texto = "%s %s de %s %s" % (c["jugador"], c["lado"], c["linea"], NOMBRE[c["mercado"]])
                suyo = next((j for j in (fila.get("picks") or {}).get("jugadores", []) if j["jugador"] == c["jugador"]), None)
                pierna = dict(_pierna(juego, texto, c), porque=porque(c, suyo))
                todas.append((bool(c.get("preliminar")), -puntaje, juego, c["jugador"], pierna))
        todas.sort(key=lambda t: t[:4])
        elegidas, usados = [], {}
        for tope in (1, 2):  # primero una por partido; si faltan, hasta dos
            for _, _, juego, quien, pierna in todas:
                ya = usados.setdefault(juego, [])
                if len(elegidas) < piernas and len(ya) < tope and quien not in ya:
                    ya.append(quien)
                    elegidas.append(pierna)
        if len(elegidas) >= 2:
            p = 1.0
            for x in elegidas:
                p *= x["p"]
            salida[seccion] = {"piernas": elegidas, "p": round(p, 3)}
    return salida


def evaluar_jugador(c, minutos, margen):
    """(puntaje, a favor, en contra, solo datos) de un pick ya filtrado por el análisis numérico.

    Solo pesan los argumentos que ayudaron en la prueba con datos reales (30-dic-2026): bajas (+6.2), historial
    reciente (+1.8) y rival a su posición (+2.1). Lo demás se muestra como dato."""
    favor, contra, datos, puntaje = [], [], [], c["p"]
    mas = c["lado"] == "más"
    k, n = (c.get("historial") or [0, 0])[:2]
    if n >= 8:
        puntaje += 0.15 * (k / n - c["p"])
        (favor if k / n >= c["p"] - 0.03 else contra).append("Cumplió %d de sus últimos %d" % (k, n))
    if str(c.get("causa") or "").startswith("baja"):
        puntaje += 0.03 if mas else -0.03
        (favor if mas else contra).append(c["causa"][0].upper() + c["causa"][1:])
    pos = c.get("rival_pos")
    if pos is not None and abs(pos) >= 5:
        ayuda = (pos > 0) == mas
        puntaje += 0.01 if ayuda else -0.01
        (favor if ayuda else contra).append("A su posición, el rival permite %+d%% en %s" % (pos, NOMBRE[c["mercado"]]))
    rival = c.get("rival")
    if rival is not None and abs(rival) >= 3:
        datos.append("En general, el rival permite %+d%% en %s" % (rival, NOMBRE[c["mercado"]]))
    if minutos and c.get("necesita_min") is not None:
        datos.append("Se le proyectan %.0f min y la línea equivale a ~%d" % (minutos, c["necesita_min"]))
    if abs(margen) >= 13 and minutos and minutos >= 30 and mas:
        datos.append("Posible paliza: los titulares pueden descansar")
    if c.get("calidad") == "A":
        datos.append("Minutos estables y muestra amplia")
    elif c.get("razon"):
        datos.append(c["razon"][0].upper() + c["razon"][1:])
    if c.get("preliminar"):  # no se probó: es disponibilidad, no estadística
        puntaje -= 0.04
        contra.append("Falta confirmar quién juega")
    if c.get("contradice"):
        datos.append("Su historial no coincide con la probabilidad")
    return puntaje, favor, contra, datos


def jugadores(fila, picks, cfg):
    salida = []
    for seccion in ("alta", "oportunidad"):
        mejores = candidatos_reco(fila, picks, seccion, cfg)
        if not mejores:
            continue
        puntaje, c, favor, contra, datos = max(mejores, key=lambda x: x[0])
        fuerza = len(favor) - len(contra)
        salida.append({"seccion": seccion, "tipo": "jugador", "equipo": c["equipo"], "jugador": c["jugador"],
                       "mercado": c["mercado"], "lado": c["lado"], "linea": c["linea"], "p": c["p"],
                       "momio_min": c["momio_min"], "subida": c.get("subida", 0), "puntaje": round(puntaje, 3),
                       "de": len({(x[1]["jugador"], x[1]["mercado"]) for x in mejores}),
                       "texto": "%s %s de %s %s" % (c["jugador"], c["lado"], c["linea"], NOMBRE[c["mercado"]]),
                       "favor": favor, "contra": contra, "datos": datos, "fuerza": fuerza,
                       "nivel": "fuerte" if fuerza >= 2 else "media" if fuerza >= 1 else "floja"})
    return salida


def partido(fila, cfg=None):
    """fila: el partido de la página, con proyección y, si hay, sus picks."""
    cfg = dict(CFG, **(cfg or {}))
    salida = total(fila, cfg) + spread(fila, cfg) + equipos(fila, cfg) + periodos(fila, cfg)
    if fila.get("picks"):
        salida += jugadores(fila, fila["picks"], cfg)
    return sin_menos(fila, salida)


def sin_menos(fila, opciones):
    """Con un titular en su 1er o 2o partido de regreso no se recomienda "menos" de puntos: medido en 2025-26 y
    2026-27, esos partidos salen con 2 a 5 puntos más de lo proyectado frente al resto."""
    equipos = {r["equipo"] for r in fila.get("regresa_hoy") or []}
    if not equipos:
        return opciones
    return [o for o in opciones if not (o.get("lado") == "menos" and (
        o["tipo"] in ("total", "periodo") or (o["tipo"] == "equipo" and o.get("equipo") in equipos)))]


def mejores(filas, cuantas=5, por_partido=2):
    """Las mejores de la jornada en cada sección. seccion del resultado: total, spread, equipo, alta, oportunidad
    (las tres primeras usan su versión "oportunidad", la línea más cercana a la real)."""
    salida = {}
    for seccion in SECCIONES:
        todas = []
        for fila in filas:
            juego = "%s @ %s" % (fila.get("visita"), fila.get("local"))
            # solo partidos que no han empezado: las líneas vencidas no se muestran
            for x in (fila.get("recomienda") or []) if fila.get("estado", "pre") == "pre" else []:
                if seccion in ("alta", "oportunidad"):
                    if x["tipo"] == "jugador" and x["seccion"] == seccion:
                        todas.append((x["puntaje"], x["fuerza"], juego, x))
                elif x["tipo"] == seccion and x["seccion"] == "oportunidad":
                    # mitades y cuartos no tienen argumentos probados: se ordenan por probabilidad
                    orden = (x["p"], 0) if seccion == "periodo" else (x["fuerza"], len(x["favor"]))
                    todas.append(orden + (juego, x))
        cuenta, elegidas = {}, []
        for _, _, juego, x in sorted(todas, key=lambda t: (-t[0], -t[1], t[2])):
            if cuenta.get(juego, 0) < por_partido:
                cuenta[juego] = cuenta.get(juego, 0) + 1
                elegidas.append(dict(x, partido=juego))
            if len(elegidas) == cuantas:
                break
        salida[seccion] = elegidas
    return salida


def escalera(fila, cfg=None):
    """Líneas de partido alrededor de la principal, para el generador de parlays (total, equipos y spread)."""
    cfg = dict(CFG, **(cfg or {}))
    d, l, v = fila["duela"], fila["local"], fila["visita"]
    t, m = (fila.get("linea") or {}).get("total"), fila.get("mercado_margen")
    salida = []

    def pasos(principal, maximo):
        return [principal + i for i in range(-int(maximo), int(maximo) + 1)]

    def sumar(tipo, linea, p, texto, **mas):
        salida.append(dict(mas, tipo=tipo, linea=linea, p=round(p, 3), texto=texto))

    listas = [("total", None, d["total"], t, cfg["sigma_total"], cfg["alt_total"])]
    for eq, pts, signo in ((l, d["local"], 1), (v, d["visita"], -1)):
        listas.append(("equipo", eq, pts, None if t is None or m is None else (t + signo * m) / 2,
                       cfg["sigma_equipo"], cfg["alt_equipo"]))
    for tipo, eq, duela, linea, sigma, maximo in listas:
        centro = _centro(duela, linea, cfg)
        for L in pasos(_media_linea(centro if linea is None else linea), maximo):
            for lado, signo in (("más", 1), ("menos", -1)):
                texto = "%s %s de %s%s" % (eq or "Total", lado, L, " puntos" if eq else "")
                sumar(tipo, L, _fi(signo * (centro - L) / sigma), texto, lado=lado, **({"equipo": eq} if eq else {}))
    for eq, signo in ((l, 1), (v, -1)):
        centro = signo * _centro(d["margen"], m, cfg)
        for h in pasos(_media_linea(-centro if m is None else -signo * m), cfg["alt_spread"]):
            sumar("spread", h, _fi((centro + h) / cfg["sigma_margen"]), "%s %+.1f" % (eq, h), equipo=eq)
    return sin_menos(fila, salida)


ESQUEMA_PARLAYS = """
CREATE TABLE IF NOT EXISTS parlays(jornada TEXT, creado TEXT, datos TEXT, PRIMARY KEY(jornada, creado));
CREATE TRIGGER IF NOT EXISTS parlays_fijos BEFORE UPDATE ON parlays BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS parlays_completos BEFORE DELETE ON parlays BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def guardar_parlays(db, jornada, cuando, combinadas, partidos):
    """partidos: {"VIS @ LOC": id}. Se guardan antes de jugar y no se pueden cambiar."""
    db.executescript(ESQUEMA_PARLAYS)
    if not combinadas:
        return
    datos = {s: {"p": x["p"], "piernas": [dict(c, pid=partidos.get(c["partido"])) for c in x["piernas"]]}
             for s, x in combinadas.items()}
    db.execute("INSERT OR IGNORE INTO parlays VALUES(?,?,?)", (str(jornada), cuando, json.dumps(datos)))


def _calificar_pierna(db, c, creado):
    """"ganada", "perdida", "anulada" o "pendiente"."""
    fila = db.execute("SELECT inicio,local,visita,pts_local,pts_visita,estado,caja,aviso,cuartos_local,cuartos_visita "
                      "FROM partidos WHERE id=?", (c.get("pid"),)).fetchone()
    if not fila:
        return "pendiente"
    inicio, local, visita, pl, pv, estado, con_caja, aviso, q_local, q_visita = fila
    if estado != "final" or pl is None or pv is None or (c["tipo"] == "jugador" and not con_caja):
        return "pendiente"
    if aviso or _fecha(creado) >= _fecha(inicio):
        return "anulada"
    caja = {(eq, clave(n)): {"min": mn, "pts": p, "reb": r, "ast": a, "tri": t} for eq, n, mn, p, r, a, t in
            db.execute("SELECT equipo,nombre,min,pts,reb,ast,triples FROM jugadores WHERE partido=?", (c["pid"],))}
    cuartos = [[int(n) for n in (q or "").split(",") if n] for q in (q_local, q_visita)]
    gano = _resultado(c, local, visita, pl, pv, caja, cuartos)
    return "anulada" if gano is None else "ganada" if gano else "perdida"


def historial_parlays(db, cuantos=14):
    """Por jornada cuenta la última versión guardada antes del primer partido; si no hay, la primera que se guardó."""
    db.executescript(ESQUEMA_PARLAYS)
    tipos, ultimos = {}, []
    for (jornada,) in db.execute("SELECT DISTINCT jornada FROM parlays ORDER BY jornada").fetchall():
        fotos = db.execute("SELECT creado,datos FROM parlays WHERE jornada=? ORDER BY creado", (jornada,)).fetchall()
        inicios = []
        for c in [c for x in json.loads(fotos[0][1]).values() for c in x["piernas"]]:
            r = db.execute("SELECT inicio FROM partidos WHERE id=?", (c.get("pid"),)).fetchone()
            if r:
                inicios.append(_fecha(r[0]))
        previas = [f for f in fotos if inicios and _fecha(f[0]) < min(inicios)]
        creado, datos = previas[-1] if previas else fotos[0]
        for tipo, x in json.loads(datos).items():
            piernas = [{"texto": c["texto"], "partido": c["partido"], "p": c["p"],
                        "estado": _calificar_pierna(db, c, creado)} for c in x["piernas"]]
            estados = [c["estado"] for c in piernas]
            estado = ("perdido" if "perdida" in estados else "pendiente" if "pendiente" in estados
                      else "ganado" if "ganada" in estados else "anulado")
            g = tipos.setdefault(tipo, {"n": 0, "ganados": 0, "piernas": 0, "piernas_ganadas": 0, "p": 0.0})
            if estado in ("ganado", "perdido"):
                g["n"] += 1
                g["ganados"] += estado == "ganado"
                g["p"] += x["p"]
            g["piernas"] += sum(e in ("ganada", "perdida") for e in estados)
            g["piernas_ganadas"] += estados.count("ganada")
            ultimos.append({"jornada": jornada, "tipo": tipo, "estado": estado, "piernas": piernas})
    for g in tipos.values():
        p = g.pop("p")
        g["dicho"] = round(100 * p / g["n"]) if g["n"] else None
    return {"tipos": tipos, "ultimos": ultimos[::-1][:cuantos]}


def guardar(db, pid, cuando, lista):
    db.execute("INSERT OR IGNORE INTO recomendaciones VALUES(?,?,?)", (pid, cuando, json.dumps(lista)))


def _resultado(x, local, visita, pl, pv, caja, cuartos=None):
    """1 ganó, 0 perdió, None no cuenta."""
    if x["tipo"] == "periodo":
        n = 2 if x["tramo"] == "1ª mitad" else 1
        if not cuartos or len(cuartos[0]) < n or len(cuartos[1]) < n:
            return None
        a, b = sum(cuartos[0][:n]), sum(cuartos[1][:n])
        if x["mercado"] == "total":
            return None if a + b == x["linea"] else int((a + b > x["linea"]) == (x["lado"] == "más"))
        real = (a - b if x["equipo"] == local else b - a) + x.get("linea", 0)
        return None if real == 0 else int(real > 0)
    if x["tipo"] == "jugador":
        j = caja.get((x["equipo"], clave(x["jugador"])))
        if not j or not j["min"]:
            return None
        real = sum(j[s] for s in PARTES[x["mercado"]])
    elif x["tipo"] == "spread":
        real = (pl - pv) if x["equipo"] == local else (pv - pl)
        return None if real + x["linea"] == 0 else int(real + x["linea"] > 0)
    else:
        real = pl + pv if x["tipo"] == "total" else (pl if x["equipo"] == local else pv)
    return None if real == x["linea"] else int((real > x["linea"]) == (x["lado"] == "más"))


def _fecha(texto):
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))


def resumen(db):
    """Cómo les ha ido a las recomendaciones: la última guardada antes de empezar cada partido."""
    db.executescript(ESQUEMA)
    cuenta, ultimas = {}, []
    filas = db.execute("SELECT id,dia,inicio,local,visita,pts_local,pts_visita,caja,aviso,"
                       "cuartos_local,cuartos_visita FROM partidos "
                       "WHERE estado='final' AND id IN (SELECT partido FROM recomendaciones) ORDER BY dia,id").fetchall()
    for pid, dia, inicio, local, visita, pl, pv, con_caja, aviso, q_local, q_visita in filas:
        lista = None
        for creado, datos in db.execute("SELECT creado,datos FROM recomendaciones WHERE partido=? "
                                        "ORDER BY creado DESC", (pid,)):
            try:
                if _fecha(creado) < _fecha(inicio):
                    lista = json.loads(datos)
                    break
            except (ValueError, TypeError):
                continue
        if not lista or pl is None or pv is None:
            continue
        caja = {(eq, clave(n)): {"min": mn, "pts": p, "reb": r, "ast": a, "tri": t} for eq, n, mn, p, r, a, t in
                db.execute("SELECT equipo,nombre,min,pts,reb,ast,triples FROM jugadores WHERE partido=?",
                           (pid,))} if con_caja and not aviso else {}
        for x in lista:
            try:
                cuartos = None if aviso else [[int(n) for n in q.split(",") if n] for q in (q_local, q_visita)]
            except (ValueError, AttributeError):
                cuartos = None
            gano = _resultado(x, local, visita, pl, pv, caja, cuartos)
            if gano is None:
                continue
            tipo = "jugador" if x["tipo"] == "jugador" else x["tipo"]
            g = cuenta.setdefault((tipo, x["seccion"]), {"n": 0, "ganados": 0, "p": 0.0})
            g["n"] += 1
            g["ganados"] += gano
            g["p"] += x["p"]
            ultimas.append({"dia": dia, "partido": "%s @ %s" % (visita, local), "texto": x["texto"], "gano": gano})
    return {"grupos": [{"tipo": t, "seccion": s, "n": g["n"], "ganados": g["ganados"],
                        "dicho": round(100 * g["p"] / g["n"])} for (t, s), g in sorted(cuenta.items())],
            "ultimas": ultimas[::-1][:40]}
