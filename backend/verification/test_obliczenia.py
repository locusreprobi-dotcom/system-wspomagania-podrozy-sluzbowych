from datetime import datetime, timedelta

from django.test import SimpleTestCase

from config.calculations import calculate_settlement

D_KR = "45.00"
D_ZAG = "200.00"
START = datetime(2026, 3, 2, 6, 0)


def period(hours: int, minutes: int = 0) -> dict:
    end = START + timedelta(hours=hours, minutes=minutes)
    return {"start": START.isoformat(), "end": end.isoformat()}


def days(q: int, **per_day) -> list[dict]:
    return [dict(per_day.get(f"d{j}", {})) for j in range(1, q + 1)]


def domestic(hours, minutes=0, q=1, **fields) -> dict:
    segment = {"type": "domestic", **period(hours, minutes), "rate": D_KR, "days": days(q)}
    segment.update(fields)
    return segment


def foreign(hours, minutes=0, q=1, **fields) -> dict:
    segment = {
        "type": "foreign", **period(hours, minutes), "rate": D_ZAG,
        "lodging_limit": "600.00", "days": days(q),
    }
    segment.update(fields)
    return segment


def totals(*segments, transport=None, advance="0") -> dict:
    data = {"segments": list(segments), "advance": advance}
    if transport is not None:
        data["transport"] = transport
    return calculate_settlement(data)["totals_pln"]


LUNCH = {"meals": {"lunch": True}}
ALL_MEALS = {"meals": {"breakfast": True, "lunch": True, "dinner": True}}


class DietaKrajowaTest(SimpleTestCase):
    def test_J1_ponizej_8_godzin(self):
        self.assertEqual(totals(domestic(7, 59))["D_kr"], "0.00")

    def test_J2_dokladnie_8_godzin(self):
        self.assertEqual(totals(domestic(8))["D_kr"], "22.50")

    def test_J3_dokladnie_12_godzin(self):
        self.assertEqual(totals(domestic(12))["D_kr"], "22.50")

    def test_J4_ponad_12_godzin(self):
        self.assertEqual(totals(domestic(12, 1))["D_kr"], "45.00")

    def test_J5_doba_i_8_godzin(self):
        self.assertEqual(totals(domestic(32, q=2))["D_kr"], "67.50")

    def test_J6_doba_i_ponad_8_godzin(self):
        self.assertEqual(totals(domestic(32, 1, q=2))["D_kr"], "90.00")

    def test_J7_sniadanie_i_obiad(self):
        day = {"meals": {"breakfast": True, "lunch": True}}
        self.assertEqual(totals(domestic(24, days=[day]))["D_kr"], "11.25")

    def test_J8_trzy_posilki(self):
        self.assertEqual(totals(domestic(24, days=[ALL_MEALS]))["D_kr"], "0.00")


class DietaZagranicznaTest(SimpleTestCase):
    def test_J9_do_8_godzin(self):
        self.assertEqual(totals(foreign(4))["D_zag"], "66.67")

    def test_J10_doba_i_8_godzin(self):
        self.assertEqual(totals(foreign(32, q=2))["D_zag"], "266.67")

    def test_J11_doba_i_12_godzin(self):
        self.assertEqual(totals(foreign(36, q=2))["D_zag"], "300.00")

    def test_J12_doba_i_ponad_12_godzin(self):
        self.assertEqual(totals(foreign(36, 1, q=2))["D_zag"], "400.00")

    def test_J13_posilki(self):
        day1 = {"meals": {"lunch": True, "dinner": True}}
        self.assertEqual(totals(foreign(48, q=2, days=[day1, ALL_MEALS]))["D_zag"], "130.00")

    def test_J14_minimum_25_procent(self):
        self.assertEqual(totals(foreign(12, days=[ALL_MEALS]))["D_zag"], "25.00")

    def test_J15_pobyt_w_szpitalu(self):
        segment = foreign(48, q=2, days=[{}, {"hospital": True}])
        self.assertEqual(totals(segment)["D_zag"], "250.00")


class NoclegiDojazdyPrzejazdyTest(SimpleTestCase):
    def test_J16_rachunek_ponad_limit_bez_zgody(self):
        invoice = {"amount": "1200.00", "nights": 1}
        self.assertEqual(totals(domestic(24, lodging_invoices=[invoice]))["N_kr"], "900.00")

    def test_J17_rachunek_ponad_limit_za_zgoda(self):
        invoice = {"amount": "1200.00", "nights": 1, "over_limit_approved": True}
        self.assertEqual(totals(domestic(24, lodging_invoices=[invoice]))["N_kr"], "1200.00")

    def test_J18_rachunek_za_dwie_noce(self):
        invoice = {"amount": "1500.00", "nights": 2}
        segment = domestic(48, q=2, lodging_invoices=[invoice])
        self.assertEqual(totals(segment)["N_kr"], "1500.00")

    def test_J19_ryczalt_krajowy_dwie_noce(self):
        night = {"lodging_eligible": True}
        segment = domestic(60, q=3, days=[night, night, {}])
        self.assertEqual(totals(segment)["N_kr"], "135.00")

    def test_J20_rachunek_zagraniczny(self):
        invoice = {"amount": "2000.00", "nights": 3}
        segment = foreign(72, q=3, lodging_invoices=[invoice])
        self.assertEqual(totals(segment)["N_zag"], "1800.00")

    def test_J21_ryczalt_zagraniczny(self):
        segment = foreign(24, days=[{"lodging_eligible": True}])
        self.assertEqual(totals(segment)["N_zag"], "150.00")

    def test_J22_ryczalt_komunikacji_krajowej(self):
        day = {"local_transport_eligible": True}
        segment = domestic(72, q=3, local_transport_mode="flat", days=[day, day, day])
        self.assertEqual(totals(segment)["K_kr"], "27.00")

    def test_J23_ryczalt_komunikacji_zagranicznej(self):
        day = {"local_transport_eligible": True}
        segment = foreign(72, q=3, terminal_transfers=2, days=[day, day, day])
        self.assertEqual(totals(segment)["K_zag"], "260.00")

    def test_J24_bilety_i_samochod_prywatny(self):
        transport = {
            "mode": "documents",
            "tickets": ["120.00", "80.00"],
            "private_vehicle": True,
            "vehicles": {"car_over_900": {"distance_km": "250", "rate_per_km": "1.15", "max_rate_per_km": "1.15"}},
        }
        self.assertEqual(totals(domestic(10), transport=transport)["P"], "487.50")

    def test_J25_odrebne_zasady(self):
        transport = {
            "mode": "separate_rules",
            "private_vehicle": True,
            "vehicles": {"car_over_900": {"distance_km": "250", "rate_per_km": "1.15", "max_rate_per_km": "1.15"}},
        }
        self.assertEqual(totals(domestic(10), transport=transport)["P"], "287.50")

    def test_J26_inne_wydatki_zagraniczne(self):
        segment = foreign(24, other_expenses=["180.00", "300.00"])
        self.assertEqual(totals(segment)["W_zag"], "480.00")


def trip_829_50(advance: str) -> dict:
    segment = domestic(
        38, q=2, days=[LUNCH, {}],
        local_transport_costs=["6.00", "6.00"],
        lodging_invoices=[{"amount": "450.00", "nights": 1}],
    )
    return calculate_settlement({
        "segments": [segment],
        "transport": {"tickets": ["150.00", "150.00"]},
        "advance": advance,
    })


class SaldoTest(SimpleTestCase):
    def test_J27_do_wyplaty(self):
        result = trip_829_50("500.00")
        self.assertEqual(result["totals_pln"]["C"], "829.50")
        self.assertEqual(result["totals_pln"]["R"], "329.50")
        self.assertEqual(result["balance_status"], "to_pay_employee")

    def test_J28_rozliczone(self):
        result = trip_829_50("829.50")
        self.assertEqual(result["totals_pln"]["R"], "0.00")
        self.assertEqual(result["balance_status"], "settled")

    def test_J29_do_zwrotu(self):
        result = trip_829_50("1000.00")
        self.assertEqual(result["totals_pln"]["R"], "-170.50")
        self.assertEqual(result["balance_status"], "to_refund_employer")


class DaneBledneTest(SimpleTestCase):
    def test_J30_ujemna_zaliczka(self):
        with self.assertRaisesRegex(ValueError, "advance"):
            totals(domestic(10), advance="-1")

    def test_J31_liczba_dob_niezgodna_z_q(self):
        with self.assertRaisesRegex(ValueError, r"segments\[0\]\.days"):
            totals(domestic(32, q=1))

    def test_J32_oba_warianty_przejazdow(self):
        transport = {"mode": "separate_rules", "tickets": ["120.00"]}
        with self.assertRaisesRegex(ValueError, r"transport\.tickets"):
            totals(domestic(10), transport=transport)
