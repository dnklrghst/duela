"""Parlay del día de NHL y soccer: elegir piernas, guardarlo antes de los partidos y calificarlo. Solo estándar."""
import json
from datetime import datetime, timedelta, timezone

CDMX = timezone(timedelta(hours=-6))
MAXIMO, MINIMO = 4, 2
PMIN = 0.58          # menos de esto no vale la pena
PISO = 1.25          # momio aproximado mínimo: líneas que pagan menos casi nunca se ofrecen
PAGA = 0.94          # momio aproximado = PAGA / probabilidad (la misma cuenta que la página)
DIAS_SIN_RESULTADO = 6

ESQUEMA = """
CREATE TABLE IF NOT EXISTS parlays(jornada TEXT, creado TEXT, datos TEXT, PRIMARY KEY(jornada, creado));
CREATE TRIGGER IF NOT EXISTS parlays_fijos BEFORE UPDATE ON parlays BEGIN SELECT RAISE(ABORT, 'no se modifica'); END;
CREATE TRIGGER IF NOT EXISTS parlays_completos BEFORE DELETE ON parlays BEGIN SELECT RAISE(ABORT, 'no se borra'); END;
"""


def sirve(p, piso=PISO):
    return p >= PMIN and PAGA / p >= piso


def elegir(opciones, piso=PISO):
    """La pierna más probable de cada partido (la casa solo deja una) y, de esas, las 4 más probables."""
    mejor = {}
    for c in opciones:
        if sirve(c["p"], piso) and c["p"] > mejor.get(c["pid"], {"p": 0})["p"]:
            mejor[c["pid"]] = c
    piernas = sorted(mejor.values(), key=lambda c: (-c["p"], c["pid"]))[:MAXIMO]
    return piernas if len(piernas) >= MINIMO else []


def _cuando(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def jornada(inicio):
    return _cuando(inicio).astimezone(CDMX).date().isoformat()


def guardar(db, ahora, inicios, opciones, piso=PISO):
    """inicios = hora de todos los partidos que hay; opciones = posibles piernas (con pid e inicio).
    Guarda, por día, lo que se elegiría con los partidos que aún no empiezan. Solo si cambió."""
    db.executescript(ESQUEMA)
    primero = {}
    for t in sorted(inicios, key=_cuando):
        primero.setdefault(jornada(t), t)
    for dia, inicio in primero.items():
        libres = [c for c in opciones if jornada(c["inicio"]) == dia and _cuando(c["inicio"]) > ahora]
        if not any(jornada(t) == dia and _cuando(t) > ahora for t in inicios):
            continue
        piernas = elegir(libres, piso)
        ultima = db.execute("SELECT datos FROM parlays WHERE jornada=? ORDER BY creado DESC LIMIT 1", (dia,)).fetchone()
        if ultima:
            if json.loads(ultima[0])["piernas"] == piernas:
                continue
        elif not piernas:
            continue
        texto = json.dumps({"primero": inicio, "piernas": piernas}, ensure_ascii=False, sort_keys=True)
        db.execute("INSERT OR IGNORE INTO parlays VALUES(?,?,?)", (dia, ahora.isoformat(timespec="seconds"), texto))


def oficiales(db):
    """[(día, piernas)]: la última versión guardada antes del primer partido del día; si no hay, la primera."""
    db.executescript(ESQUEMA)
    dias = {}
    for dia, creado, datos in db.execute("SELECT jornada,creado,datos FROM parlays ORDER BY jornada,creado"):
        dias.setdefault(dia, []).append((_cuando(creado), json.loads(datos)))
    salida = []
    for dia, fotos in dias.items():
        primero = min(_cuando(d["primero"]) for _, d in fotos)
        previas = [d for c, d in fotos if c < primero]
        piernas = (previas[-1] if previas else fotos[0][1])["piernas"]
        if piernas:
            salida.append((dia, piernas))
    return salida


def resumen(db, ahora, calificar, cuantos=14):
    """(parlay de hoy o del siguiente día, historial). calificar(pierna) = True, False o None (sin resultado)."""
    lista = oficiales(db)
    hoy = ahora.astimezone(CDMX).date().isoformat()
    actual = next(({"dia": dia, "piernas": piernas, "p": _junta(piernas)} for dia, piernas in lista if dia >= hoy), None)
    tipo, ultimos, dicho = {"n": 0, "ganados": 0, "piernas": 0, "piernas_ganadas": 0}, [], 0.0
    for dia, piernas in lista:
        if dia > hoy:
            continue
        marcadas = []
        for c in piernas:
            r = calificar(c)
            vieja = (ahora - _cuando(c["inicio"])).days >= DIAS_SIN_RESULTADO
            estado = "ganada" if r else "perdida" if r is not None else "anulada" if vieja else "pendiente"
            marcadas.append({"texto": c["texto"], "partido": c["partido"], "p": c["p"], "estado": estado})
        estados = [c["estado"] for c in marcadas]
        estado = ("perdido" if "perdida" in estados else "pendiente" if "pendiente" in estados
                  else "ganado" if "ganada" in estados else "anulado")
        if estado in ("ganado", "perdido"):
            tipo["n"] += 1
            tipo["ganados"] += estado == "ganado"
            dicho += _junta(piernas)
        tipo["piernas"] += sum(e in ("ganada", "perdida") for e in estados)
        tipo["piernas_ganadas"] += estados.count("ganada")
        ultimos.append({"jornada": dia, "estado": estado, "piernas": marcadas})
    tipo["dicho"] = round(100 * dicho / tipo["n"]) if tipo["n"] else None
    return actual, {"total": tipo, "ultimos": ultimos[::-1][:cuantos]}


def _junta(piernas):
    p = 1.0
    for c in piernas:
        p *= c["p"]
    return round(p, 4)
