"""NFL fase 5: ¿el momio que te ofrecen paga lo justo? Lo abre Lineas_NFL.cmd. No guarda nada.

Dos cuentas: "según la línea" (el mercado, la más confiable) y "según Duela". Sin ventaja demostrada.
"""
import json
import math
import sys

from core import util
from sports.nfl import probabilidades as pr, recolector as r, vivo

COLCHON = 0.05   # retorno mínimo para no llamarlo "apenas justo"
VIEJA_H = 3


def distribuciones(juego, prob):
    """{fuente: (distribución del margen, distribución del total)}"""
    mar, tot = prob["margen"], prob["total"]
    salida = {"duela": (pr.distribucion(juego["margen"], mar["sigma_duela"], mar["pesos"]),
                        pr.distribucion(juego["total_duela"], tot["sigma_duela"], tot["pesos"], True))}
    if juego["linea"]:
        salida["linea"] = (pr.distribucion(-juego["linea"]["spread_local"], mar["sigma"], mar["pesos"]),
                           pr.distribucion(juego["linea"]["total"], tot["sigma"], tot["pesos"], True))
    return salida


def cuentas(juego, prob, apuesta, linea, momio):
    """apuesta: 'local', 'visita', 'mas' o 'menos'. {fuente: (gana, pierde, empate, retorno)}"""
    salida = {}
    for fuente, (mar, tot) in distribuciones(juego, prob).items():
        if apuesta in ("mas", "menos"):
            g, p, e = pr.total_lado(tot, linea, apuesta == "mas")
        else:
            g, p, e = pr.del_lado(mar, linea, 1 if apuesta == "local" else -1)
        salida[fuente] = (g, p, e, g * momio + e - 1)
    return salida


def veredicto(c, momio):
    if "linea" not in c:
        return "Sin línea guardada: solo con la cuenta de Duela no alcanza para decidir."
    g, p, e, retorno = c["linea"]
    if abs(g - (1 - e) / momio) > 0.2:
        return "Posible error: revisa la línea y el momio."
    if retorno <= 0:
        extra = " Solo Duela lo ve bien, y la línea acierta más." if c["duela"][3] >= COLCHON else ""
        return "NO conviene: paga menos de lo justo según la línea." + extra
    if retorno < COLCHON:
        return "NO conviene: paga apenas lo justo."
    if c["duela"][3] >= COLCHON:
        return "Paga más de lo justo en las dos cuentas. Ventaja NO comprobada: tómalo como práctica."
    return "DUDOSO: la línea dice que paga bien y Duela no."


def explicar(c, momio):
    texto = []
    for fuente, titulo in (("linea", "Según la línea"), ("duela", "Según Duela  ")):
        if fuente in c:
            g, p, e, retorno = c[fuente]
            texto.append("  %s: ganas %2.0f%%%s · momio justo %.2f · retorno esperado %+d%%" % (
                titulo, 100 * g, " (se devuelve %.0f%%)" % (100 * e) if e >= 0.005 else "",
                pr.momio_justo(g, p), round(100 * retorno)))
    texto.append("  => " + veredicto(c, momio))
    return "\n".join(texto)


def medio(x):
    return math.floor(x * 2 + 0.5) / 2


def peldanos(juego, prob):
    """Líneas principal y alternas con su momio justo.
    (fuente, [(línea local, justo local, justo visita)], [(total, justo más, justo menos)])"""
    base = "linea" if juego["linea"] else "duela"
    mar, tot = distribuciones(juego, prob)[base]
    spread = juego["linea"]["spread_local"] if juego["linea"] else medio(-juego["margen"])
    total = juego["linea"]["total"] if juego["linea"] else medio(juego["total_duela"])
    margenes, totales = [], []
    for d in (-7, -3.5, -1, 0, 1, 3.5, 7):
        li = medio(spread + d)
        a, b = pr.del_lado(mar, li), pr.del_lado(mar, -li, -1)
        margenes.append((li + 0.0, pr.momio_justo(*a[:2]), pr.momio_justo(*b[:2])))
    for d in (-7, -3.5, 0, 3.5, 7):
        li = medio(total + d)
        a, b = pr.total_lado(tot, li, True), pr.total_lado(tot, li, False)
        totales.append((li, pr.momio_justo(*a[:2]), pr.momio_justo(*b[:2])))
    return base, margenes, totales


def escalera(juego, prob):
    base, margenes, totales = peldanos(juego, prob)
    texto = ["Líneas y momio justo, según %s:" % ("la línea" if base == "linea" else "Duela")]
    for li, a, b in margenes:
        texto.append("  %s %+5g  justo %5.2f     %s %+5g  justo %5.2f" % (
            juego["local"], li, a, juego["visita"], 0.0 - li, b))
    for li, a, b in totales:
        texto.append("  Más de %g  justo %5.2f     Menos de %g  justo %5.2f" % (li, a, li, b))
    return "\n".join(texto)


def favorito(margen, local, visita):
    return "parejo" if abs(margen) < 0.05 else "%s -%.1f" % (local if margen > 0 else visita, abs(margen))


def resumen(juego, ahora):
    l = juego["linea"]
    texto = ["%s @ %s   %s" % (juego["visita"], juego["local"], juego["inicio"].astimezone().strftime("%d/%m %H:%M")),
             "  Duela: %s, total %.1f" % (favorito(juego["margen"], juego["local"], juego["visita"]),
                                          juego["total_duela"])]
    if l:
        horas = (ahora - r.fecha(l["visto"])).total_seconds() / 3600
        texto.append("  Línea: %s, total %g (guardada hace %.0f h%s)" % (
            favorito(-l["spread_local"], juego["local"], juego["visita"]), l["total"], horas,
            "; corre Actualizar.cmd para tener la de ahora" if horas > VIEJA_H else ""))
    else:
        texto.append("  Sin línea guardada.")
    q = juego["qb"]
    texto.append("  Quarterbacks supuestos: %s / %s (si no son esos, no confíes en Duela)" % (
        q.get("visita") or "?", q.get("local") or "?"))
    if l and (abs(juego["margen"] + l["spread_local"]) >= 6 or abs(juego["total_duela"] - l["total"]) >= 6):
        texto.append("  OJO: Duela difiere mucho de la línea; casi seguro hay algo que Duela no sabe.")
    return "\n".join(texto + ["  " + n for n in juego["notas"]])


def numero(texto):
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        return None


def pedir_apuestas(juego, prob, preguntar, decir):
    local, visita = juego["local"], juego["visita"]
    while True:
        que = preguntar("\nApuesta (%s, %s, mas, menos; Enter para volver): " % (local, visita)).strip().upper()
        que = que.replace("Á", "A")
        if not que:
            return
        apuesta = {local.upper(): "local", visita.upper(): "visita", "MAS": "mas", "MENOS": "menos"}.get(que)
        if not apuesta:
            decir("No entendí. Escribe las siglas del equipo, mas o menos.")
            continue
        es_total = apuesta in ("mas", "menos")
        texto = preguntar("Línea (%s): " % ("puntos, ej. 44.5" if es_total else
                                            "ej. -3.5 o +7; Enter si es solo ganar")).strip()
        linea = 0.0 if not texto and not es_total else numero(texto)
        momio = numero(preguntar("Momio (ej. 1.91): "))
        if linea is None or (linea * 2) % 1 or momio is None or momio <= 1:
            decir("Revisa: la línea va entera o en .5 y el momio es mayor que 1.")
            continue
        decir(explicar(cuentas(juego, prob, apuesta, linea, momio), momio))


def menu(juegos, prob, ahora, preguntar=input, decir=util.hablar):
    while True:
        decir("")
        for i, j in enumerate(juegos, 1):
            decir("%2d) %s @ %s  %s" % (i, j["visita"], j["local"], j["inicio"].astimezone().strftime("%d/%m %H:%M")))
        texto = preguntar("\nNúmero de partido (Enter para salir): ").strip()
        if not texto:
            return
        if not texto.isdigit() or not 1 <= int(texto) <= len(juegos):
            decir("Ese número no está.")
            continue
        juego = juegos[int(texto) - 1]
        decir("\n" + resumen(juego, ahora) + "\n\n" + escalera(juego, prob))
        pedir_apuestas(juego, prob, preguntar, decir)


def principal(raiz=util.RAIZ):
    par = json.loads(pr.PARAMETROS.read_text(encoding="utf-8"))
    ahora = util.ahora_utc()
    util.hablar("Calculando...")
    juegos, avisos = vivo.cargar(raiz, ahora, par)
    for a in avisos:
        util.hablar("AVISO: " + a)
    if not juegos:
        return 1
    util.hablar("PRÁCTICA: no hay ninguna ventaja demostrada contra las casas.")
    try:
        menu(juegos, par["prob"], ahora)
    except (EOFError, KeyboardInterrupt):
        pass
    return 0


if __name__ == "__main__":
    util.hablar("== NFL: ¿paga lo justo? ==")
    sys.exit(principal())
