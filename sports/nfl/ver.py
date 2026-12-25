"""Muestra lo guardado de NFL, sin usar internet ni cambiar nada. Lo abre Ver_NFL.cmd."""
import json
from datetime import timedelta

from core import util
from sports.nfl import previas
from sports.nfl import recolector as r


def ultima(db, tabla, pid, extra="", valores=()):
    x = db.execute("SELECT datos FROM %s WHERE partido=? %s ORDER BY visto DESC LIMIT 1" % (tabla, extra),
                   (pid,) + tuple(valores)).fetchone()
    return json.loads(x[0]) if x else None


def lineas_de_texto(db, ahora):
    salida = []
    filas = []
    for pid, inicio, local, visita, visto in db.execute(
            "SELECT id,inicio,local,visita,visto_antes FROM partidos"):
        d = r.fecha(inicio)
        if d and ahora - timedelta(days=3) < d < ahora + timedelta(days=r.DIAS_ADELANTE):
            filas.append((d, pid, local, visita, visto))
    for d, pid, local, visita, visto in sorted(filas):
        l = db.execute("SELECT spread_local,total FROM lineas WHERE partido=? ORDER BY fuente<>'ESPN', visto DESC "
                       "LIMIT 1", (pid,)).fetchone()
        texto = "%s  %s @ %s" % (d.astimezone().strftime("%d/%m %H:%M"), visita, local)
        texto += ("  (local %s, total %s)" % ("?" if l[0] is None else "%+g" % l[0],
                                              "?" if l[1] is None else "%g" % l[1])) if l else "  (sin línea)"
        salida.append(texto)
        if d <= ahora:
            previo = r.fecha(visto) if visto else None
            salida.append("      ya empezó; " + ("última foto %d min antes" % ((d - previo).total_seconds() // 60)
                                                 if previo else "NO se guardó nada antes"))
            continue
        q = ultima(db, "qb", pid)
        if q:
            salida.append("      QB: %s / %s" % (q.get("visita") or "?", q.get("local") or "?"))
        for eq in (visita, local):
            bajas = ultima(db, "bajas", pid, "AND equipo=?", (eq,))
            if bajas:
                qb_mal = ["%s (%s)" % (j, e) for j, pos, e in bajas if pos == "QB"]
                salida.append("      %s: %d en la lista de lesionados%s" % (
                    eq, len(bajas), "; QB: " + ", ".join(qb_mal) if qb_mal else ""))
        c = ultima(db, "clima", pid)
        if c:
            salida.append("      clima: viento %s mph, %s °F, lluvia %s%%" % (
                c["viento_mph"], c["temp_f"], "?" if c["prob_lluvia"] is None else c["prob_lluvia"]))
    return salida


def principal():
    db = r.abrir(util.RAIZ)
    db.executescript(previas.ESQUEMA)
    texto = lineas_de_texto(db, util.ahora_utc())
    db.close()
    util.hablar("\n".join(texto) if texto else "Todavía no hay nada guardado. Corre Actualizar.cmd.")


if __name__ == "__main__":
    principal()
