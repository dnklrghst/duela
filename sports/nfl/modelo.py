"""NFL fase 3: modelo de equipo y referencias. No usa nada de la NBA.

Cada semana se proyecta SOLO con partidos de fechas anteriores al primer partido de esa semana.
Modelo: puntos esperados por jugada (EPA) de cada ofensiva y defensiva, ajustados por el rival, pesando más lo
reciente. Referencias: "el local gana por N", Elo con margen y la línea de cierre.
El ajuste por quarterback y lesiones está en ajustes.py.
"""
import math

DESDE = 2015          # primera temporada con jugadas
LOCALIA_N = 800       # partidos previos (unas 3 temporadas) para estimar cuánto pesa jugar en casa


def cargar_partidos(db):
    cols = ("game_id", "season", "week", "gameday", "home_team", "away_team", "home_score", "away_score",
            "location", "spread_line", "total_line", "home_qb_id", "away_qb_id")
    filas = db.execute("SELECT %s FROM partidos WHERE season>=? ORDER BY gameday, game_id" % ",".join(cols),
                       (DESDE,)).fetchall()
    return [dict(zip(cols, f)) for f in filas]


def cargar_jugadas(db, limite_wp):
    """{(partido, ofensiva): (suma de EPA, jugadas)}. Solo pases y carreras con sentido competitivo:
    sin rodillas, sin spikes, sin conversiones de 2 y sin jugadas con el partido ya decidido."""
    q = """SELECT game_id, posteam, SUM(epa), COUNT(*) FROM jugadas
           WHERE play_type IN ('pass','run') AND epa IS NOT NULL AND posteam IS NOT NULL
             AND COALESCE(qb_kneel,0)=0 AND COALESCE(qb_spike,0)=0 AND COALESCE(two_point_attempt,0)=0
             AND (wp IS NULL OR (wp>=? AND wp<=?))
           GROUP BY game_id, posteam"""
    return {(g, t): (s, n) for g, t, s, n in db.execute(q, (limite_wp, 1 - limite_wp))}


def semanas(partidos):
    """Partidos agrupados por (temporada, semana), en orden de fecha."""
    grupos = {}
    for p in partidos:
        grupos.setdefault((p["season"], p["week"]), []).append(p)
    return sorted(grupos.values(), key=lambda g: min(p["gameday"] for p in g))


def jugado(p):
    return p["home_score"] is not None and p["away_score"] is not None


def en_casa(p):
    return 0 if p["location"] == "Neutral" else 1


def fuerzas(obs, penal_of, penal_def, vueltas=15):
    """Mínimos cuadrados con freno hacia el promedio. obs: (ofensiva, defensiva, casa, EPA por jugada, peso).
    casa vale +1 si la ofensiva es local, -1 si es visitante y 0 en sede neutral.
    En defensa, positivo = permite más (peor)."""
    of, df, liga, casa = {}, {}, 0.0, 0.0
    if not obs:
        return of, df
    peso_total = sum(o[4] for o in obs)
    por_of, por_def = {}, {}
    for o in obs:
        por_of.setdefault(o[0], []).append(o)
        por_def.setdefault(o[1], []).append(o)
    peso_casa = sum(o[4] * o[2] * o[2] for o in obs)
    for _ in range(vueltas):
        liga = sum(w * (y - of.get(a, 0) - df.get(b, 0) - casa * h) for a, b, h, y, w in obs) / peso_total
        if peso_casa:
            casa = sum(w * h * (y - liga - of.get(a, 0) - df.get(b, 0)) for a, b, h, y, w in obs) / peso_casa
        for equipo, lista in por_of.items():
            of[equipo] = (sum(w * (y - liga - df.get(b, 0) - casa * h) for _, b, h, y, w in lista)
                          / (sum(o[4] for o in lista) + penal_of))
        for equipo, lista in por_def.items():
            df[equipo] = (sum(w * (y - liga - of.get(a, 0) - casa * h) for a, _, h, y, w in lista)
                          / (sum(o[4] for o in lista) + penal_def))
    return of, df


def caracteristicas(partidos, jugadas, conf):
    """Para cada partido, lo que se sabía antes de su semana: ventaja en EPA (margen), suma de EPA (total),
    cuánto vale la casa y el promedio de puntos de la liga."""
    historia = []   # (temporada, número de semana corrido, partido)
    salida = {}
    for numero, grupo in enumerate(semanas(partidos)):
        temporada = grupo[0]["season"]
        corte = min(p["gameday"] for p in grupo)
        previos = [(s, n, p) for s, n, p in historia if p["gameday"] < corte]
        obs = []
        for s, n, p in previos:
            if temporada - s > 2:
                continue
            peso = conf["olvido"] ** (numero - n - 1) * conf["arrastre"] ** (temporada - s)
            for of_, def_, h in ((p["home_team"], p["away_team"], 1), (p["away_team"], p["home_team"], -1)):
                dato = jugadas.get((p["game_id"], of_))
                if dato and dato[1]:
                    obs.append((of_, def_, h * en_casa(p), dato[0] / dato[1], dato[1] * peso))
        of, df = fuerzas(obs, conf["penal_of"], conf["penal_of"] * conf["mult_def"])
        casas = [p["home_score"] - p["away_score"] for _, _, p in previos if en_casa(p)][-LOCALIA_N:]
        totales = [p["home_score"] + p["away_score"] for _, _, p in previos][-LOCALIA_N:]
        localia = sum(casas) / len(casas) if casas else 2.0
        promedio = sum(totales) / len(totales) if totales else 45.0
        for p in grupo:
            h, a = p["home_team"], p["away_team"]
            ataque_h = of.get(h, 0) + df.get(a, 0)
            ataque_a = of.get(a, 0) + df.get(h, 0)
            salida[p["game_id"]] = {"dif": ataque_h - ataque_a, "suma": ataque_h + ataque_a,
                                    "localia": localia * en_casa(p), "promedio": promedio,
                                    "con_datos": h in of and a in of}
        historia += [(temporada, numero, p) for p in grupo if jugado(p)]
    return salida


def elo(partidos, conf):
    """Margen esperado del local según Elo, calculado antes de cada semana."""
    fuerza, temporada, salida, por_contar = {}, None, {}, []

    def contar(antes_de):
        """Suma a las fuerzas los resultados ya conocidos (fecha anterior a antes_de)."""
        listos = [x for x in por_contar if x[0] < antes_de]
        por_contar[:] = [x for x in por_contar if x[0] >= antes_de]
        for _, h, a, c in sorted(listos):
            fuerza[h], fuerza[a] = fuerza.get(h, 1500) + c, fuerza.get(a, 1500) - c

    for grupo in semanas(partidos):
        contar(min(p["gameday"] for p in grupo))
        if grupo[0]["season"] != temporada:
            contar("9999")
            fuerza = {k: 1500 + (v - 1500) * conf["arrastre"] for k, v in fuerza.items()}
            temporada = grupo[0]["season"]
        for p in grupo:
            h, a = p["home_team"], p["away_team"]
            dif = fuerza.get(h, 1500) - fuerza.get(a, 1500) + conf["casa"] * en_casa(p)
            salida[p["game_id"]] = dif / 25
            if not jugado(p):
                continue
            m = p["home_score"] - p["away_score"]
            real = 1 if m > 0 else 0 if m < 0 else 0.5
            k = conf["k"] * math.log(abs(m) + 1) * 2.2 / (0.001 * (dif if real == 1 else -dif) + 2.2)
            por_contar.append((p["gameday"], h, a, k * (real - 1 / (1 + 10 ** (-dif / 400)))))
    return salida


def pendiente(pares):
    """Mejor multiplicador b para y ≈ b*x."""
    abajo = sum(x * x for x, _ in pares)
    return sum(x * y for x, y in pares) / abajo if abajo else 0.0


def proyectar(c, coef):
    """(margen del local, total) a partir de las características de un partido."""
    return (c["localia"] + coef["b_margen"] * c["dif"],
            c["promedio"] + coef["a_total"] + coef["b_total"] * c["suma"])


def ajustar_coef(partidos, car, temporadas):
    g = [(p, car[p["game_id"]]) for p in partidos if p["season"] in temporadas and jugado(p)]
    b = pendiente([(c["dif"], p["home_score"] - p["away_score"] - c["localia"]) for p, c in g])
    xs = [c["suma"] for _, c in g]
    ys = [p["home_score"] + p["away_score"] - c["promedio"] for p, c in g]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    bt = pendiente([(x - mx, y - my) for x, y in zip(xs, ys)])
    return {"b_margen": round(b, 3), "a_total": round(my - bt * mx, 3), "b_total": round(bt, 3)}
