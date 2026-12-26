"""NFL picks P3: de la proyección a la probabilidad de pasar una línea.

Yardas: se usa cuánto se desviaron de verdad los jugadores con una proyección parecida (no es curva normal: hay
ceros y colas largas). Conteos (recepciones, acarreos, pases): binomial negativa o Poisson ajustada a los errores
reales. Anotador: Poisson corregida para que el porcentaje dicho salga. Todo se ajusta con 2017-2022.
"""
import math
from bisect import bisect_right

from sports.nfl import proyecciones as pr

YARDAS = ("yardas_pase", "yardas_carrera", "yardas_recepcion", "yardas_carrera_recepcion")
CAJONES, CORTES = 10, 200
MINIMO_CASOS = 200
DIFERENCIA = 0.03   # lo dicho y lo que pasó deben diferir menos de 3 puntos (igual que NBA)


def logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def logistica(x):
    return 1 / (1 + math.exp(-x))


def ajustar_logistica(pares, vueltas=30):
    """(a, b) tal que logit(p') = a + b*logit(p) explique mejor lo que pasó (Newton)."""
    a, b = 0.0, 1.0
    datos = [(logit(p), y) for p, y in pares]
    for _ in range(vueltas):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in datos:
            q = logistica(a + b * x)
            w = q * (1 - q)
            ga, gb = ga + y - q, gb + (y - q) * x
            haa, hab, hbb = haa + w, hab + w * x, hbb + w * x * x
        det = haa * hbb - hab * hab
        a, b = a + (hbb * ga - hab * gb) / det, b + (haa * gb - hab * ga) / det
    return [round(a, 4), round(b, 4)]


def ajustar(casos_por_mercado):
    """casos_por_mercado: {mercado: [(proyección, lo que hizo)]} de las temporadas de ajuste."""
    dist = {}
    for mercado, casos in casos_por_mercado.items():
        if mercado == "anota":
            continue
        casos = sorted((mu, y) for mu, y in casos if mu > 0.05)
        if mercado in YARDAS:
            tam = len(casos) // CAJONES
            cajones = []
            for i in range(CAJONES):
                grupo = casos[i * tam: (i + 1) * tam if i < CAJONES - 1 else len(casos)]
                razones = sorted(y / max(mu, 1.0) for mu, y in grupo)
                cortes = [round(razones[int((k + 0.5) * len(razones) / CORTES)], 3) for k in range(CORTES)]
                cajones.append([round(grupo[0][0], 1), cortes])
            dist[mercado] = {"tipo": "yardas", "cajones": cajones}
        else:
            factor = sum(y for _, y in casos) / sum(mu for mu, _ in casos)
            extra = sum((y - factor * mu) ** 2 - factor * mu for mu, y in casos) / sum((factor * mu) ** 2
                                                                                       for mu, _ in casos)
            dist[mercado] = {"tipo": "conteo", "factor": round(factor, 4), "extra": round(max(extra, 0.0), 4)}
    td = casos_por_mercado["anota"]
    dist["anota"] = {"tipo": "td", "1": ajustar_logistica([(pr.probabilidad_td(mu)[0], y >= 1) for mu, y in td]),
                     "2": ajustar_logistica([(pr.probabilidad_td(mu)[1], y >= 2) for mu, y in td])}
    return dist


def conteos(media, extra, tope=80):
    """Probabilidad de 0, 1, 2... (Poisson si no sobra variación; si sobra, binomial negativa)."""
    if extra < 1e-3:
        p, salida = math.exp(-media), []
        for k in range(tope):
            salida.append(p)
            p *= media / (k + 1)
    else:
        r = 1 / extra
        q = media / (media + r)
        p, salida = (1 - q) ** r, []
        for k in range(tope):
            salida.append(p)
            p *= q * (k + r) / (k + 1)
    return salida


def mas_y_empate(dist, mercado, mu, linea):
    """(probabilidad de pasar la línea, probabilidad de quedar exactamente en ella)."""
    d = dist[mercado]
    if d["tipo"] == "yardas":
        inicios = [c[0] for c in d["cajones"]]
        razones = d["cajones"][max(0, bisect_right(inicios, mu) - 1)][1]
        valores = [round(x * max(mu, 1.0)) for x in razones]
        return (sum(v > linea for v in valores) / len(valores), sum(v == linea for v in valores) / len(valores))
    probs = conteos(max(mu * d["factor"], 0.01), d["extra"])
    mas = sum(p for k, p in enumerate(probs) if k > linea)
    empate = probs[int(linea)] if linea == int(linea) and 0 <= linea < len(probs) else 0.0
    return min(mas, 1.0), empate


def anota(dist, promedio):
    """(probabilidad de 1 o más TD, de 2 o más), corregidas."""
    crudas = pr.probabilidad_td(promedio)
    uno, dos = (logistica(a + b * logit(p)) for p, (a, b) in zip(crudas, (dist["anota"]["1"], dist["anota"]["2"])))
    return uno, min(dos, uno)


def lineas_de_prueba(mercado, historia):
    """Sin líneas históricas: la mediana reciente del jugador (como la estimaría Duela) y dos alternas."""
    v = sorted(x[mercado] for x in historia[-10:])
    mediana = (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2
    return sorted({int(mediana * f) + 0.5 for f in (0.7, 1.0, 1.3)})


def banda(p):
    return str(int(min(p, 0.999) * 10) * 10)


def calibrar(dist, casos_por_mercado):
    """{mercado: {banda: {casos, dicho, real, calibrado}}} con el lado que Duela ve más probable.
    casos_por_mercado: {mercado: [(proyección, lo que hizo, historia)]}."""
    suma = {}
    for mercado, casos in casos_por_mercado.items():
        for mu, real, historia in casos:
            if mercado == "anota":
                for nombre, p, ocurrio in zip(("anota_1", "anota_2"), anota(dist, mu), (real >= 1, real >= 2)):
                    s = suma.setdefault(nombre, {}).setdefault(banda(p), [0, 0.0, 0])
                    s[0], s[1], s[2] = s[0] + 1, s[1] + p, s[2] + ocurrio
                continue
            for linea in lineas_de_prueba(mercado, historia):
                mas = mas_y_empate(dist, mercado, mu, linea)[0]
                lado = mas >= 0.5
                p = mas if lado else 1 - mas
                s = suma.setdefault(mercado, {}).setdefault(banda(p), [0, 0.0, 0])
                s[0], s[1], s[2] = s[0] + 1, s[1] + p, s[2] + (real > linea if lado else real < linea)
    return {m: {b: {"casos": n, "dicho": round(d / n, 3), "real": round(r / n, 3),
                    "calibrado": n >= MINIMO_CASOS and abs(d / n - r / n) < DIFERENCIA}
                for b, (n, d, r) in sorted(bandas.items(), key=lambda x: int(x[0]))} for m, bandas in suma.items()}
