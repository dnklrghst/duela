import sqlite3
import unittest
from datetime import datetime, timezone

from sports.nba import datos, recomendar, ventaja

ANTES = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
LUEGO = datetime(2026, 12, 1, 18, tzinfo=timezone.utc)
TARDE = datetime(2026, 12, 2, 2, tzinfo=timezone.utc)
PARTIDO = {"id": "1", "estado": "pre", "local": "BOS", "visita": "NY", "inicio": "2026-12-02T00:00Z"}


def base():
    db = sqlite3.connect(":memory:")
    db.executescript(datos.ESQUEMA)
    db.executescript(ventaja.ESQUEMA)
    return db


def fila(margen, spread, estado=None):
    return {"duela": {"margen": margen, "total": 220, "ausentes": {}}, "linea": {"detalle": "BOS " + spread, "total": 224},
            "bajas": {"BOS": [{"jugador": "Ana", "estado": estado}] if estado else []}, "descanso": {},
            "picks": {"jugadores": [{"equipo": "BOS", "jugador": "Beto", "min": 34}]}}


def guardar(db, f, cuando):
    ventaja.guardar(db, [PARTIDO], [f], cuando, datos.margen_mercado)


class Ventaja(unittest.TestCase):
    def test_solo_guarda_antes_de_empezar_y_si_cambio(self):
        db = base()
        guardar(db, fila(8, "-4.5"), ANTES)
        guardar(db, fila(8, "-4.5"), LUEGO)
        guardar(db, fila(2, "-4.5"), TARDE)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM fotos").fetchone()[0], 1)

    def test_las_fotos_no_se_modifican_ni_borran(self):
        db = base()
        guardar(db, fila(8, "-4.5"), ANTES)
        for orden in ("DELETE FROM fotos", "UPDATE fotos SET datos='x'"):
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute(orden)

    def test_cambios_movimiento_y_autopsia(self):
        db = base()
        guardar(db, fila(8, "-4.5"), ANTES)
        guardar(db, fila(6, "-6.0", "Out"), datetime(2026, 12, 1, 22, tzinfo=timezone.utc))
        c = ventaja.cambios(db, "1")
        self.assertEqual((c["bajas"][0]["ahora"], c["casa"]), ("Out", [4.5, 6.0]))
        db.execute("INSERT INTO partidos(id,dia,inicio,local,visita,pts_local,pts_visita,cuartos_local,estado) "
                   "VALUES('1','2026-12-01','2026-12-02T00:00Z','BOS','NY',130,100,'30,30,35,35','final')")
        db.execute("INSERT INTO jugadores VALUES('1','BOS','9','Beto',1,10,0,0,0,0)")
        m = ventaja.medir(db)
        self.assertEqual(m["movimiento"]["hacia"], 1)
        todos = next(s for s in m["situaciones"] if s["mercado"] == "Spread" and s["grupo"] == "Todos")
        self.assertEqual((todos["ganadas"], todos["n"], todos["estado"]), (1, 1, "en sombra"))
        causas = " ".join(ventaja.autopsia(db)[0]["causas"])
        self.assertIn("Paliza", causas)
        self.assertIn("Beto jugó 10 min", causas)

    def test_linea_final_solo_si_se_vio_cerca_del_inicio(self):
        db = base()
        db.execute("INSERT INTO partidos(id,inicio,local,visita) VALUES('1','2026-12-02T00:00Z','BOS','NY')")
        guardar(db, fila(8, "-4.5"), ANTES)   # 12 horas antes
        self.assertIsNone(ventaja.linea_final(db, "1"))
        db.executescript(recomendar.ESQUEMA)
        lado = {"seccion": "oportunidad"}
        recomendar.guardar(db, "1", ANTES.isoformat(timespec="seconds"), [
            dict(lado, tipo="spread", equipo="NY"), dict(lado, tipo="total", lado="más"),
            dict(lado, tipo="equipo", equipo="BOS", lado="más")])
        guardar(db, fila(8, "-6.0"), datetime(2026, 12, 1, 23, tzinfo=timezone.utc))
        self.assertEqual(ventaja.linea_final(db, "1")["casa"], 6.0)
        m = ventaja.movimiento_recomendadas(db)
        self.assertEqual((m["spread"]["contra"], m["total"]["igual"], m["equipo"]["hacia"]), (1, 1, 1))

    def test_la_compuerta_exige_muestra_y_resultado_fuera_de_ella(self):
        self.assertEqual(ventaja.compuerta([1] * 199), "en sombra")
        self.assertEqual(ventaja.compuerta([1, 0] * 150), "no pasa")
        self.assertEqual(ventaja.compuerta([1] * 150 + [1, 0] * 75), "no pasa")
        self.assertEqual(ventaja.compuerta([1, 1, 1, 0] * 75), "validada")


if __name__ == "__main__":
    unittest.main()
