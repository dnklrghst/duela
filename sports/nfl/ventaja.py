"""NFL fase 7: medir si hay ventaja. Lo llama pagina.py en cada Actualizar.

Antes de cada partido guarda una foto de lo que decía Duela y de la línea de ese momento. Las fotos no se pueden
modificar ni borrar. Al terminar el partido compara. Nada se llama "ventaja" sin pasar la misma compuerta de la NBA:
al menos 200 casos, ganar en la primera mitad y, en la segunda (fuera de muestra), que aun el extremo bajo del
intervalo supere lo necesario para no perder a momio 1.91. (La compuerta está copiada: no se toca el código NBA.)

  Publicación: la primera foto con línea y con el historial al día. Contra esa línea se califica.
  Cierre: la última línea de la MISMA fuente vista antes del inicio. Solo cuenta para "se movió hacia Duela" si
  el programa revisó en las 3 horas previas.
"""
import hashlib
import json
from math import sqrt

from sports.nfl import probabilidades as pr, recolector as r

EQUILIBRIO = 1 / 1.91
MINIMO_CASOS = 200
MINUTOS_CIERRE = 180
SEPARA = 3          # puntos de diferencia con la línea para la segunda situación
ATRASADO = "Al historial le faltan"   # así empieza el aviso de vivo.py

ESQUEMA = """
CREATE TABLE IF NOT EXISTS fotos(partido TEXT, creado TEXT, datos TEXT, PRIMARY KEY(partido, creado));
CREATE TRIGGER IF NOT EXISTS fotos_fijas BEFORE UPDATE ON fotos BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS fotos_completas BEFORE DELETE ON fotos BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def abrir(raiz):
    db = r.abrir(raiz)
    db.executescript(ESQUEMA)
    return db


def version_modelo():
    return hashlib.sha1(pr.PARAMETROS.read_bytes().replace(b"\r", b"")).hexdigest()[:8]


def guardar(db, juegos, avisos, ahora):
    """Una foto por partido que no ha empezado, solo si algo cambió. Devuelve cuántas guardó."""
    al_dia = not any(a.startswith(ATRASADO) for a in avisos)
    nuevas = 0
    for j in juegos:
        if ahora >= j["inicio"]:
            continue
        l = db.execute("SELECT spread_local,total,fuente FROM lineas WHERE partido=? AND spread_local IS NOT NULL "
                       "AND total IS NOT NULL ORDER BY fuente<>'ESPN', visto DESC LIMIT 1", (j["id"],)).fetchone()
        foto = {"margen": round(j["margen"], 2), "total": round(j["total_duela"], 2),
                "linea": None if not l else {"spread_local": l[0], "total": l[1], "fuente": l[2]},
                "qb": j["qb"], "notas": j["notas"], "al_dia": al_dia, "modelo": version_modelo()}
        texto = json.dumps(foto, sort_keys=True, ensure_ascii=False)
        previa = db.execute("SELECT datos FROM fotos WHERE partido=? ORDER BY creado DESC LIMIT 1", (j["id"],)).fetchone()
        if not previa or previa[0] != texto:
            nuevas += db.execute("INSERT OR IGNORE INTO fotos VALUES(?,?,?)",
                                 (j["id"], ahora.isoformat(timespec="seconds"), texto)).rowcount
    db.commit()
    return nuevas


def _bajo(ganadas, n, z=1.96):
    """Extremo bajo del intervalo de Wilson."""
    if not n:
        return 0.0
    p = ganadas / n
    return (p + z * z / (2 * n) - z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def compuerta(resultados):
    """resultados: 1 ganó / 0 perdió, en orden de fecha."""
    n = len(resultados)
    if n < MINIMO_CASOS:
        return "en sombra"
    a, b = resultados[:n // 2], resultados[n // 2:]
    return "validada" if sum(a) / len(a) > EQUILIBRIO and _bajo(sum(b), len(b)) > EQUILIBRIO else "no pasa"


def _cierre(db, partido, fuente, inicio, visto_antes):
    """(spread_local, total) de cierre, o None si nadie revisó cerca del inicio."""
    visto = r.fecha(visto_antes) if visto_antes else None
    if not visto or not 0 <= (inicio - visto).total_seconds() <= MINUTOS_CIERRE * 60:
        return None
    return db.execute("SELECT spread_local,total FROM lineas WHERE partido=? AND fuente=? AND spread_local IS NOT NULL "
                      "AND total IS NOT NULL ORDER BY visto DESC LIMIT 1", (partido, fuente)).fetchone()


def _terminados(db):
    """Partidos terminados que tienen fotos, en orden de fecha: (partido, fotos)."""
    filas = db.execute("SELECT DISTINCT p.id,p.inicio,p.local,p.visita,p.pts_local,p.pts_visita,p.visto_antes "
                       "FROM partidos p JOIN fotos f ON f.partido=p.id WHERE p.estado='final' AND p.tipo<>'PRE' "
                       "AND p.pts_local IS NOT NULL").fetchall()
    for pid, texto, local, visita, pl, pv, visto in sorted(filas, key=lambda x: (x[1], x[0])):
        inicio = r.fecha(texto)
        fotos = [json.loads(d) for c, d in db.execute("SELECT creado,datos FROM fotos WHERE partido=? ORDER BY creado",
                                                      (pid,)) if inicio and r.fecha(c) < inicio]
        if fotos:
            yield {"id": pid, "inicio": inicio, "local": local, "visita": visita, "pl": pl, "pv": pv,
                   "visto_antes": visto}, fotos


def medir(db):
    movimiento = {"hacia": 0, "contra": 0, "igual": 0}
    casos, ultimos = {}, []
    ganador = {"n": 0, "duela": 0, "linea": 0}
    terminados = sin_contar = sin_cierre = 0
    for p, fotos in _terminados(db):
        buenas = [f for f in fotos if f["al_dia"] and f["linea"]]
        if not buenas:
            sin_contar += 1
            continue
        terminados += 1
        pub = buenas[0]
        linea = pub["linea"]
        cierre = _cierre(db, p["id"], linea["fuente"], p["inicio"], p["visto_antes"])
        sin_cierre += cierre is None
        margen, total = p["pl"] - p["pv"], p["pl"] + p["pv"]
        fila = {"local": p["local"], "visita": p["visita"], "dia": p["inicio"].isoformat(timespec="minutes"),
                "marcador": [p["pv"], p["pl"]], "duela": [round(pub["margen"], 1), round(pub["total"], 1)],
                "linea": [linea["spread_local"], linea["total"]], "spread": None, "total": None}
        for mercado, clave, duela, casa, real, final in (
                ("Spread", "spread", pub["margen"], -linea["spread_local"], margen, cierre and -cierre[0]),
                ("Total", "total", pub["total"], linea["total"], total, cierre and cierre[1])):
            dif = duela - casa
            if final is not None and abs(dif) >= 1:
                paso = (final - casa) * (1 if dif > 0 else -1)
                movimiento["hacia" if paso > 0 else "contra" if paso < 0 else "igual"] += 1
            if dif == 0:
                continue
            if real == casa:
                fila[clave] = "empate"
                continue
            gano = int((dif > 0) == (real > casa))
            fila[clave] = "acertó" if gano else "falló"
            casos.setdefault((mercado, "Todos"), []).append(gano)
            if abs(dif) >= SEPARA:
                casos.setdefault((mercado, "Duela se separa %d o más" % SEPARA), []).append(gano)
        if margen and pub["margen"] and linea["spread_local"]:   # sin empates ni "parejos", para comparar igual
            ganador["n"] += 1
            ganador["duela"] += (pub["margen"] > 0) == (margen > 0)
            ganador["linea"] += (linea["spread_local"] < 0) == (margen > 0)
        ultimos.append(fila)
    situaciones = [{"mercado": m, "grupo": g, "n": len(x), "ganadas": sum(x), "estado": compuerta(x)}
                   for (m, g), x in sorted(casos.items())]
    return {"fotografiados": db.execute("SELECT COUNT(DISTINCT partido) FROM fotos").fetchone()[0],
            "terminados": terminados, "sin_contar": sin_contar, "sin_cierre": sin_cierre, "movimiento": movimiento,
            "situaciones": situaciones, "ganador": ganador, "minimo": MINIMO_CASOS, "ultimos": ultimos[::-1][:10]}


def registrar(raiz, juegos, avisos, ahora):
    """Guarda las fotos nuevas y devuelve la medición."""
    db = abrir(raiz)
    try:
        guardar(db, juegos, avisos, ahora)
        return medir(db)
    finally:
        db.close()
