from datetime import datetime
from decimal import Decimal
from fractions import Fraction

from django.test import SimpleTestCase

from config.allocation import (
    Stage,
    cost_objects_error,
    day_weights,
    night_weights,
    route_weights,
    split_by_weights,
    time_weights,
)

TRIP_START = datetime(2026, 3, 2, 6, 0)
TRIP_END = datetime(2026, 3, 4, 18, 0)
STAGES = [
    Stage(datetime(2026, 3, 2, 10, 0), datetime(2026, 3, 3, 16, 0), "P1", "Warszawa"),
    Stage(datetime(2026, 3, 3, 20, 0), datetime(2026, 3, 4, 15, 0), "P2", "Kraków"),
]


def split(amount: str, weights) -> dict:
    return {key: str(value) for key, value in split_by_weights(Decimal(amount), weights).items()}


class AlokacjaTest(SimpleTestCase):
    def test_A1_dieta_wedlug_czasu(self):
        weights = time_weights(TRIP_START, TRIP_END, STAGES)
        hours = {key: value / 3_600_000_000 for key, value in weights.items()}
        self.assertEqual(hours, {"P1": 36, "P2": 24})
        self.assertEqual(split("135.00", weights), {"P1": "81.00", "P2": "54.00"})

    def test_A2_noclegi_wedlug_nocy(self):
        nights = [
            (datetime(2026, 3, 3, 0, 0), Fraction("67.50")),
            (datetime(2026, 3, 4, 0, 0), Fraction("67.50")),
        ]
        weights = night_weights(nights, STAGES)
        self.assertEqual(split("135.00", weights), {"P1": "67.50", "P2": "67.50"})

    def test_A3_ryczalt_komunikacji_wedlug_dob(self):
        days = [
            (datetime(2026, 3, 2, 6, 0), datetime(2026, 3, 3, 6, 0), Fraction(9)),
            (datetime(2026, 3, 3, 6, 0), datetime(2026, 3, 4, 6, 0), Fraction(9)),
            (datetime(2026, 3, 4, 6, 0), datetime(2026, 3, 4, 18, 0), Fraction(9)),
        ]
        weights = day_weights(days, STAGES)
        self.assertEqual(weights, {"P1": Fraction("13.5"), "P2": Fraction("13.5")})
        self.assertEqual(split("27.00", weights), {"P1": "13.50", "P2": "13.50"})

    def test_A4_bilety_wedlug_tras_hipotetycznych(self):
        routes = [("Wrocław", "Warszawa"), ("Warszawa", "Kraków"), ("Kraków", "Wrocław")]
        prices = [Fraction(150), Fraction(100), Fraction(70)]
        weights = route_weights(prices, routes, STAGES, "Wrocław", "Wrocław")
        self.assertEqual(weights, {"P1": Fraction(300), "P2": Fraction(140)})
        self.assertEqual(split("320.00", weights), {"P1": "218.18", "P2": "101.82"})

    def test_A5_suma_czesci_rowna_kwocie(self):
        weights = time_weights(TRIP_START, TRIP_END, STAGES)
        for amount in ("135.00", "0.01", "100.00", "829.50", "1675.92"):
            with self.subTest(kwota=amount):
                parts = split_by_weights(Decimal(amount), weights)
                self.assertEqual(sum(parts.values()), Decimal(amount))

    def test_A6_trzy_obiekty_kosztowe(self):
        self.assertIsNotNone(cost_objects_error(["P1", "P2", "P3"]))

    def test_A7_obiekt_nie_w_ciaglym_bloku(self):
        self.assertIsNotNone(cost_objects_error(["P1", "P2", "P1"]))
        self.assertIsNone(cost_objects_error(["P1", "P1", "P2"]))
