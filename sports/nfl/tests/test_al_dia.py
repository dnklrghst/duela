import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from sports.nfl import al_dia


class AlDia(unittest.TestCase):
    def test_baja_una_vez_al_dia_y_reintenta_si_falla(self):
        veces, ahora = [], datetime(2027, 1, 2, tzinfo=timezone.utc)
        bien = lambda raiz, cuando, hablar: veces.append(1) and 0
        mal = lambda raiz, cuando, hablar: 1
        callado = lambda *a: None
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(al_dia.cargar(d, ahora, callado, (mal,)), 1)
            self.assertEqual(al_dia.cargar(d, ahora, callado, (bien,)), 0)
            al_dia.cargar(d, ahora + timedelta(hours=5), callado, (bien,))
            self.assertEqual(len(veces), 1)
            al_dia.cargar(d, ahora + timedelta(hours=30), callado, (bien,))
            self.assertEqual(len(veces), 2)


if __name__ == "__main__":
    unittest.main()
