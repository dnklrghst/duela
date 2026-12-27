"""Soccer S4: el resto de mercados de resultado, las mitades y las tarjetas. Solo biblioteca estándar.

- Resultado (3 vías, doble oportunidad, empate no apuesta, hándicap, ambos anotan): salen de la MISMA tabla de
  marcadores del modelo de goles; no se ajusta nada nuevo.
- Mitades: el mismo modelo de goles, aprendiendo cada mitad por separado (solo donde hay marcador al descanso).
- Tarjetas: el mismo modelo de conteo de las esquinas, con sus propios ajustes. Cada amarilla y cada roja cuentan 1.
Todo es a 90 minutos más reposición. Champions no se incluye: no hay con qué comparar ligas de forma honesta.
"""
from sports.soccer import esquinas as q, modelo as m

MITADES = ("1t", "2t")
HANDICAPS = (-1.5, -1.0, 1.0, 1.5)        # los que se examinan (±0.5 es lo mismo que 3 vías / doble oportunidad)
TARJETAS_TOTAL = (2.5, 3.5, 4.5, 5.5, 6.5)
TARJETAS_EQUIPO = (0.5, 1.5, 2.5, 3.5)
PISO_TARJETAS = 0.4


def margen(mat):
    """{goles del local menos goles de la visita: probabilidad}."""
    d = {}
    for i, fila in enumerate(mat):
        for j, v in enumerate(fila):
            d[i - j] = d.get(i - j, 0.0) + v
    return d


def handicap(dif, h):
    """(gana, devuelve) del local con hándicap h (entero o con medio)."""
    return (sum(v for k, v in dif.items() if k + h > 0), sum(v for k, v in dif.items() if k + h == 0))


def resultado(mat):
    """Probabilidades de los mercados de resultado a partir de la tabla de marcadores."""
    dif = margen(mat)
    gana, empata = handicap(dif, 0)
    pierde = max(0.0, 1 - gana - empata)
    return {"tres": (gana, empata, pierde), "ambos": sum(v for fila in mat[1:] for v in fila[1:]),
            "handicap": {h: handicap(dif, h) for h in HANDICAPS}}


def cargar_mitad(db, liga, mitad):
    """Partidos con marcador al descanso, con los goles de UNA mitad en el lugar de los del partido."""
    salida = []
    for f, t, a, b, ha, hb, ga, gb in db.execute(
            "SELECT fecha,temporada,local,visita,ht_local,ht_visita,goles_local,goles_visita FROM partidos "
            "WHERE liga=? AND ht_local IS NOT NULL AND ht_visita IS NOT NULL AND goles_local>=ht_local "
            "AND goles_visita>=ht_visita ORDER BY fecha, local", (liga,)):
        x, y = (ha, hb) if mitad == "1t" else (ga - ha, gb - hb)
        salida.append({"fecha": f, "temporada": t, "local": a, "visita": b, "goles_local": x, "goles_visita": y,
                       "puerta_local": None, "puerta_visita": None})
    return salida


def cargar_tarjetas(db, liga, conf_goles):
    """Partidos con tarjetas. Se guardan con los nombres de columna del modelo de conteo (el de esquinas)."""
    todos = m.cargar_partidos(db, liga)
    ventaja = dict(zip(((p["fecha"], p["local"]) for p in todos), q.ventajas(todos, conf_goles)))
    salida = []
    for f, t, a, b, x, y in db.execute(
            "SELECT fecha,temporada,local,visita,amarillas_local+rojas_local,amarillas_visita+rojas_visita "
            "FROM partidos WHERE liga=? AND fecha>=? AND amarillas_local IS NOT NULL AND rojas_local IS NOT NULL "
            "AND amarillas_visita IS NOT NULL AND rojas_visita IS NOT NULL ORDER BY fecha, local",
            (liga, q.DESDE)):
        salida.append({"fecha": f, "temporada": t, "local": a, "visita": b, "esquinas_local": x,
                       "esquinas_visita": y, "tiros_local": None, "tiros_visita": None,
                       "ventaja": ventaja.get((f, a), 0.0)})
    return salida
