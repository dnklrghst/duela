"""Puntos, posesiones y minutos por periodo a partir de la jugada por jugada."""


def reloj(texto):
    partes = str(texto).split(":")
    return int(partes[0]) * 60 + float(partes[1]) if len(partes) == 2 else float(partes[0])


def leer_periodos(resumen):
    """Devuelve (filas de equipo, {(id jugador, periodo): segundos})."""
    jugadas = resumen.get("plays") or []
    if not jugadas:
        return [], {}
    abrev, en_cancha = {}, {}
    for eq in resumen["boxscore"]["players"]:
        tid = str(eq["team"]["id"])
        abrev[tid] = eq["team"]["abbreviation"]
        en_cancha[tid] = {str(a["athlete"]["id"]) for a in eq["statistics"][0]["athletes"] if a.get("starter")}
    equipos, segundos = {}, {}
    periodo, antes = 0, 0.0

    def correr(hasta):
        for quinteto in en_cancha.values():
            for j in quinteto:
                segundos[(j, periodo)] = segundos.get((j, periodo), 0) + antes - hasta

    for x in jugadas:
        p, t = x["period"]["number"], reloj(x["clock"]["displayValue"])
        if p != periodo:
            if periodo:
                correr(0)
            periodo, antes = p, 720.0 if p <= 4 else 300.0
        if t < antes:
            correr(t)
            antes = t
        tipo = x.get("type", {}).get("text", "")
        tid = str(x.get("team", {}).get("id", ""))
        if tid not in abrev:
            continue
        if tipo == "Substitution" and len(x.get("participants", [])) == 2:
            entra, sale = (str(a["athlete"]["id"]) for a in x["participants"])
            en_cancha[tid].discard(sale)
            en_cancha[tid].add(entra)
            continue
        e = equipos.setdefault((abrev[tid], p), {"pts": 0, "tiros": 0, "libres": 0, "perdidas": 0, "reb_of": 0})
        if x.get("scoringPlay"):
            e["pts"] += int(x.get("scoreValue") or 0)
        if x.get("shootingPlay"):
            e["libres" if x.get("pointsAttempted") == 1 else "tiros"] += 1
        if "Turnover" in tipo or tipo == "Traveling":
            e["perdidas"] += 1
        if tipo == "Offensive Rebound" and x.get("participants"):  # sin rebotes "de equipo"
            e["reb_of"] += 1
    correr(0)
    return [(a, p, v["pts"], v["tiros"], v["libres"], v["perdidas"], v["reb_of"])
            for (a, p), v in sorted(equipos.items())], segundos
