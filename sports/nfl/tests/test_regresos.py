import unittest

from sports.nfl import picks


def partido(**usos):
    return [{"player_id": k, "position_group": "WR", "targets": v, "carries": 0} for k, v in usos.items()]


class Regresos(unittest.TestCase):
    def test_detecta_al_que_vuelve_y_a_su_suplente(self):
        juegos = [partido(a=10, b=3)] * 4 + [partido(b=9)] * 3
        self.assertEqual(picks.regresos(juegos), ({"a": 0}, {"a": ["b"]}))
        self.assertEqual(picks.regresos(juegos + [partido(a=7, b=6)])[0], {"a": 1})

    def test_al_tercer_partido_ya_es_normal_y_un_descanso_no_cuenta(self):
        juegos = [partido(a=10, b=3)] * 4 + [partido(b=9)] * 3 + [partido(a=8, b=4)] * 2
        self.assertEqual(picks.regresos(juegos)[0], {})
        self.assertEqual(picks.regresos([partido(a=10)] * 4 + [partido(b=2)] + [partido(a=10)])[0], {})
