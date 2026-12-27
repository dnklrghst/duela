import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

from sports.soccer import historial, jugadores as j


def fila(dia, pid, nombre, titular=1, minutos=90, tiros=2, posicion="F", equipo="A"):
    x = dict.fromkeys(j.STATS, 0)
    x.update(liga="ENG1", fecha=str(date(2026, 8, 1) + timedelta(7 * dia)), local="A", visita="B", equipo=equipo,
             player_id=pid, nombre=nombre, posicion=posicion, titular=titular, minutos=minutos, tiros=tiros)
    return x


def libro(filas):
    x = j.Libro()
    for dia in j.m_por_fecha(filas):
        x.agregar(dia)
    return x


PAR = {s: {"peso": 0.9, "k": 4, "rival": 0.5} for s in j.STATS}


class Jugadores(unittest.TestCase):
    def setUp(self):
        self.filas = [fila(d, str(i), "Jugador %d" % i) for d in range(6) for i in range(11)]
        self.filas += [fila(d, "s", "Suplente Uno", titular=0, minutos=20, tiros=0, posicion="SUB") for d in range(6)]
        self.filas.sort(key=lambda f: f["fecha"])

    def test_con_alineacion_usa_el_rol_y_quita_bajas(self):
        base = libro(self.filas)
        sin, confirmada = j.proyectar(base, "ENG1", "A", "B", True, PAR, ["tiros"])
        self.assertFalse(confirmada)
        self.assertEqual(len(sin), 12)
        titulares = [["Jugador %d" % i, "F"] for i in range(10)] + [["Súplente Uno", "F"]]
        con, confirmada = j.proyectar(base, "ENG1", "A", "B", True, PAR, ["tiros"],
                                      {"titulares": titulares, "banca": []}, ["Jugador 3"])
        self.assertTrue(confirmada)
        nombres = [x["n"] for x in con]
        self.assertNotIn("Jugador 3", nombres)
        self.assertNotIn("Jugador 10", nombres)  # no está en la alineación
        suplente = next(x for x in con if x["n"] == "Suplente Uno")
        self.assertGreater(suplente["m"], next(x for x in sin if x["n"] == "Suplente Uno")["m"])

    def test_alineacion_con_nombres_que_no_coinciden_se_ignora(self):
        lista, confirmada = j.proyectar(libro(self.filas), "ENG1", "A", "B", True, PAR, [],
                                        {"titulares": [["Otro", "F"]] * 11, "banca": []})
        self.assertFalse(confirmada)
        self.assertEqual(len(lista), 12)

    def test_cada_fecha_usa_solo_lo_anterior(self):
        antes = j.casos(self.filas)["tiros"][0.9]
        cambiadas = [dict(f, tiros=50) if f["fecha"] == self.filas[-1]["fecha"] else f for f in self.filas]
        despues = j.casos(cambiadas)["tiros"][0.9]
        self.assertEqual([(c["base"], c["min"], c["reciente"]) for c in antes],
                         [(c["base"], c["min"], c["reciente"]) for c in despues])

    def test_jugadores_se_bajan_una_vez_al_dia(self):
        pedidos = []

        def bajar(url):
            pedidos.append(url)
            raise OSError("sin red")

        with tempfile.TemporaryDirectory() as raiz:
            db = historial.abrir(raiz)
            ahora = datetime(2026, 12, 27, tzinfo=timezone.utc)
            historial.jugadores_del_dia(db, "ENG1", {}, "2627", ahora, set(), bajar)
            historial.jugadores_del_dia(db, "ENG1", {}, "2627", ahora, set(), bajar)
            self.assertEqual(len(pedidos), 2)   # si falla, se reintenta
            db.execute("INSERT INTO cargas VALUES('jugadores:ENG1',?)", (ahora.date().toordinal(),))
            historial.jugadores_del_dia(db, "ENG1", {}, "2627", ahora, set(), bajar)
            self.assertEqual(len(pedidos), 2)
            db.close()


if __name__ == "__main__":
    unittest.main()
