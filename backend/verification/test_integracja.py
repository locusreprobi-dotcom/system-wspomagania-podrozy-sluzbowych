import re
from datetime import date, timedelta
from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.roles import ROLE_ADMIN, ROLE_EMPLOYEE, get_role
from delegations.models import Budget, Settlement, TravelRequest
from integrations.models import CountryAllowance, NbpRate
from integrations.payload import prepare_calculation_input

User = get_user_model()

RATE_URL = re.compile(r"/exchangerates/rates/(?P<table>[ab])/(?P<code>[A-Z]{3})/(?P<start>[\d-]+)/(?P<end>[\d-]+)/")


class FakeResponse:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeNBP:
    def __init__(self, rates: dict, down: bool = False):
        self.rates = rates
        self.down = down
        self.calls = 0

    def get(self, url, **kwargs):
        self.calls += 1
        if self.down:
            raise requests.ConnectionError("brak połączenia")
        match = RATE_URL.search(url)
        if not match:
            return FakeResponse(404)
        start = date.fromisoformat(match["start"])
        end = date.fromisoformat(match["end"])
        series = self.rates.get((match["table"].upper(), match["code"]), {})
        found = [
            {"no": f"{match['table'].upper()}/{day}", "effectiveDate": day, "mid": mid}
            for day, mid in sorted(series.items())
            if start <= date.fromisoformat(day) <= end
        ]
        return FakeResponse(200, {"rates": found}) if found else FakeResponse(404)

    def patch(self):
        return mock.patch("integrations.nbp.requests.get", side_effect=self.get)


def every_day(code: str, mid: float, first: date, last: date) -> dict:
    days = (last - first).days + 1
    return {("A", code): {(first + timedelta(days=i)).isoformat(): mid for i in range(days)}}


class ApiTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = User.objects.create_user("pracownik_a", password="x")
        cls.other_employee = User.objects.create_user("pracownik_b", password="x")
        cls.admin = User.objects.create_user("administrator", password="x", is_staff=True)
        cls.p1 = Budget.objects.create(name="P1")
        cls.p2 = Budget.objects.create(name="P2")

    def client_for(self, user) -> APIClient:
        client = APIClient()
        if user is not None:
            client.force_login(user)
        return client

    def setUp(self):
        self.emp = self.client_for(self.employee)
        self.adm = self.client_for(self.admin)

    def create_request(self, payload: dict) -> int:
        response = self.emp.post("/api/requests/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def submit_request(self, pk: int):
        response = self.emp.post(f"/api/requests/{pk}/submit/", format="json")
        self.assertEqual(response.status_code, 200, response.data)

    def approve_request(self, pk: int, **consents):
        response = self.adm.post(
            f"/api/admin/requests/{pk}/decision/", {"decision": "approve", **consents}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)

    def submit_settlement(self, pk: int, form: dict):
        response = self.emp.post(f"/api/requests/{pk}/settlement/submit/", form, format="json")
        self.assertEqual(response.status_code, 200, response.data)

    def approve_settlement(self, pk: int):
        response = self.adm.post(
            f"/api/admin/settlements/{pk}/decision/", {"decision": "approve"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)

    def domestic_request(self) -> dict:
        return {
            "purpose": "Spotkanie z klientem",
            "departure_city": "Wrocław",
            "destination_city": "Warszawa",
            "trip_type": "domestic",
            "planned_start": "2026-03-02T06:00",
            "planned_end": "2026-03-03T20:00",
            "stages": [{
                "city": "Warszawa", "budget_id": self.p1.pk,
                "lodging": True, "lodging_mode": "invoice", "planned_lodging_cost": "450.00",
            }],
            "transport_mode": "public",
            "planned_transport_cost": "300.00",
            "local_transport_mode": "documented",
            "advance_amount": "500.00",
        }

    def domestic_settlement(self) -> dict:
        return {
            "start": "2026-03-02T06:00",
            "end": "2026-03-03T20:00",
            "days": [{"lunch": True}, {}],
            "tickets": [
                {"from": "Wrocław", "to": "Warszawa", "amount": "150.00", "expense_date": "2026-03-02"},
                {"from": "Warszawa", "to": "Wrocław", "amount": "150.00", "expense_date": "2026-03-03"},
            ],
            "local_transport": [
                {"description": "Bilet komunikacji miejskiej", "amount": "6.00", "expense_date": "2026-03-02"},
                {"description": "Bilet komunikacji miejskiej", "amount": "6.00", "expense_date": "2026-03-03"},
            ],
            "lodging": [{"hotel": "Hotel", "amount": "450.00", "nights": 1, "expense_date": "2026-03-03"}],
        }

    def approved_domestic_request(self) -> int:
        pk = self.create_request(self.domestic_request())
        self.submit_request(pk)
        self.approve_request(pk, local_transport_documents_approved=True)
        return pk


class ObiegDelegacjiTest(ApiTestCase):
    def test_I1_delegacja_krajowa(self):
        pk = self.approved_domestic_request()
        self.submit_settlement(pk, self.domestic_settlement())
        self.approve_settlement(pk)

        settlement = Settlement.objects.get(request_id=pk)
        totals = settlement.result["totals_pln"]
        self.assertEqual(
            {key: totals[key] for key in ("D", "P", "K", "N", "W", "C", "Z", "R")},
            {"D": "67.50", "P": "300.00", "K": "12.00", "N": "450.00", "W": "0.00",
             "C": "829.50", "Z": "500.00", "R": "329.50"},
        )
        self.assertEqual(settlement.status, Settlement.STATUS_APPROVED)
        self.assertEqual(settlement.request.status, TravelRequest.STATUS_APPROVED)

        pdf = self.emp.get(f"/api/requests/{pk}/settlement/pdf/")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_I2_delegacja_zagraniczna(self):
        CountryAllowance.objects.create(
            country_name="Niemcy", currency="EUR", daily_allowance="49.00", lodging_limit="150.00"
        )
        nbp = FakeNBP(every_day("EUR", 4.25, date(2026, 10, 1), date(2026, 10, 31)))
        with nbp.patch():
            pk = self.create_request({
                "purpose": "Targi",
                "departure_city": "Wrocław",
                "destination_city": "Berlin",
                "trip_type": "foreign",
                "planned_start": "2026-10-26T06:00",
                "planned_end": "2026-10-28T18:00",
                "planned_border_back": "2026-10-28T15:00",
                "stages": [{
                    "city": "Berlin", "budget_id": self.p1.pk, "country_name": "Niemcy",
                    "border_in": "2026-10-26T09:00",
                    "lodging": True, "lodging_mode": "invoice", "planned_lodging_cost": "1200.00",
                }],
                "transport_mode": "public",
            })
            self.submit_request(pk)
            self.approve_request(pk)
            self.submit_settlement(pk, {
                "start": "2026-10-26T06:00",
                "end": "2026-10-28T18:00",
                "border_back": "2026-10-28T15:00",
                "lodging": [{
                    "hotel": "Hotel", "amount": "280.00", "currency": "EUR",
                    "nights": 2, "expense_date": "2026-10-28", "place": "foreign",
                }],
            })
            self.approve_settlement(pk)

        settlement = Settlement.objects.get(request_id=pk)
        totals = settlement.result["totals_pln"]
        self.assertEqual(totals["D_kr"], "0.00")
        self.assertEqual(totals["D_zag"], "485.92")
        self.assertEqual(totals["N_zag"], "1190.00")
        self.assertEqual(totals["C"], "1675.92")
        foreign = next(s for s in settlement.calculation_input["segments"] if s["type"] == "foreign")
        self.assertEqual(foreign["rate"], "208.25")
        self.assertEqual(foreign["lodging_limit"], "637.50")
        self.assertTrue(settlement.fx_snapshot)

    def test_I3_alokacja_na_dwa_obiekty_kosztowe(self):
        pk = self.create_request({
            "purpose": "Wdrożenia u dwóch klientów",
            "departure_city": "Wrocław",
            "destination_city": "Warszawa",
            "trip_type": "domestic",
            "planned_start": "2026-03-02T06:00",
            "planned_end": "2026-03-04T18:00",
            "stages": [
                {"city": "Warszawa", "budget_id": self.p1.pk, "start": "2026-03-02T10:00",
                 "end": "2026-03-03T16:00", "lodging": True, "lodging_mode": "flat"},
                {"city": "Kraków", "budget_id": self.p2.pk, "start": "2026-03-03T20:00",
                 "end": "2026-03-04T15:00", "lodging": True, "lodging_mode": "flat"},
            ],
            "transport_mode": "public",
            "local_transport_mode": "flat",
        })
        self.submit_request(pk)
        self.approve_request(pk)
        self.submit_settlement(pk, {
            "start": "2026-03-02T06:00",
            "end": "2026-03-04T18:00",
            "tickets": [
                {"from": "Wrocław", "to": "Warszawa", "amount": "150.00", "expense_date": "2026-03-02"},
                {"from": "Warszawa", "to": "Kraków", "amount": "100.00", "expense_date": "2026-03-03"},
                {"from": "Kraków", "to": "Wrocław", "amount": "70.00", "expense_date": "2026-03-04"},
            ],
            "local_transport_days": [True, True, True],
            "lodging_flat_days": [True, True, False],
        })

        response = self.adm.get(f"/api/requests/{pk}/")
        allocation = response.data["settlement"]["allocation"]
        amounts = {row["budget"]["name"]: row["amounts"] for row in allocation["budgets"]}
        self.assertEqual(allocation["totals"]["C"], "617.00")
        self.assertEqual(
            amounts["P1"], {"D": "81.00", "P": "218.18", "K": "13.50", "N": "67.50", "W": "0.00", "C": "380.18"}
        )
        self.assertEqual(
            amounts["P2"], {"D": "54.00", "P": "101.82", "K": "13.50", "N": "67.50", "W": "0.00", "C": "236.82"}
        )


class PrzejsciaStanowTest(ApiTestCase):
    def test_I4_rozliczenie_niezaakceptowanego_wniosku(self):
        pk = self.create_request(self.domestic_request())
        self.submit_request(pk)
        response = self.emp.post(
            f"/api/requests/{pk}/settlement/submit/", self.domestic_settlement(), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Settlement.objects.filter(request_id=pk).exists())

    def test_I5_decyzja_o_wersji_roboczej(self):
        pk = self.create_request(self.domestic_request())
        response = self.adm.post(
            f"/api/admin/requests/{pk}/decision/", {"decision": "approve"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(TravelRequest.objects.get(pk=pk).status, TravelRequest.STATUS_DRAFT)

    def test_I6_zmiana_zlozonego_rozliczenia(self):
        pk = self.approved_domestic_request()
        self.submit_settlement(pk, self.domestic_settlement())
        changed = {**self.domestic_settlement(), "lodging": []}
        response = self.emp.put(f"/api/requests/{pk}/settlement/", changed, format="json")
        self.assertEqual(response.status_code, 400)
        settlement = Settlement.objects.get(request_id=pk)
        self.assertEqual(settlement.status, Settlement.STATUS_SUBMITTED)
        self.assertEqual(settlement.result["totals_pln"]["N"], "450.00")

    def test_I7_pdf_przed_akceptacja_rozliczenia(self):
        pk = self.approved_domestic_request()
        self.submit_settlement(pk, self.domestic_settlement())
        response = self.emp.get(f"/api/requests/{pk}/settlement/pdf/")
        self.assertEqual(response.status_code, 400)

    def test_I8_wycofanie_zlozonego_wniosku(self):
        pk = self.create_request(self.domestic_request())
        self.submit_request(pk)
        response = self.emp.post(f"/api/requests/{pk}/withdraw/", format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(TravelRequest.objects.get(pk=pk).status, TravelRequest.STATUS_DRAFT)

    def test_I9_anulowanie_rozliczonej_delegacji(self):
        pk = self.approved_domestic_request()
        self.submit_settlement(pk, self.domestic_settlement())
        self.approve_settlement(pk)
        response = self.adm.post(
            f"/api/requests/{pk}/cancel/", {"reason": "Pomyłka"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(TravelRequest.objects.get(pk=pk).status, TravelRequest.STATUS_APPROVED)


class UprawnieniaTest(ApiTestCase):
    def test_I10_bez_zalogowania(self):
        anonymous = self.client_for(None)
        for url in ("/api/requests/", "/api/admin/requests/", "/api/admin/users/"):
            with self.subTest(url=url):
                self.assertIn(anonymous.get(url).status_code, (401, 403))

    def test_I11_pracownik_wywoluje_funkcje_administratora(self):
        pk = self.create_request(self.domestic_request())
        self.submit_request(pk)
        calls = [
            ("post", f"/api/admin/requests/{pk}/decision/", {"decision": "approve"}),
            ("get", "/api/admin/requests/", None),
            ("get", "/api/admin/settlements/", None),
            ("post", f"/api/admin/settlements/{pk}/decision/", {"decision": "approve"}),
            ("post", "/api/budgets/", {"name": "P3"}),
            ("put", "/api/settings/", {}),
            ("get", "/api/admin/users/", None),
        ]
        for method, url, data in calls:
            with self.subTest(url=url):
                response = getattr(self.emp, method)(url, data, format="json")
                self.assertEqual(response.status_code, 403)
        self.assertEqual(TravelRequest.objects.get(pk=pk).status, TravelRequest.STATUS_SUBMITTED)
        self.assertFalse(Budget.objects.filter(name="P3").exists())

    def test_I12_cudzy_wniosek(self):
        pk = self.create_request(self.domestic_request())
        self.submit_request(pk)
        other = self.client_for(self.other_employee)
        self.assertEqual(other.get(f"/api/requests/{pk}/").status_code, 404)

    def test_I13_cudza_wersja_robocza_dla_administratora(self):
        pk = self.create_request(self.domestic_request())
        self.assertEqual(self.adm.get(f"/api/requests/{pk}/").status_code, 404)

    def test_I19_administrator_nie_tworzy_wnioskow(self):
        for method, url in (("get", "/api/requests/"), ("post", "/api/requests/"), ("post", "/api/requests/estimate/")):
            with self.subTest(url=url):
                response = getattr(self.adm, method)(url, self.domestic_request(), format="json")
                self.assertEqual(response.status_code, 403)
        self.assertFalse(TravelRequest.objects.exists())

    def test_I20_administrator_nie_zmienia_wniosku_pracownika(self):
        pk = self.create_request(self.domestic_request())
        calls = [
            ("put", f"/api/requests/{pk}/", {**self.domestic_request(), "purpose": "Zmiana"}),
            ("delete", f"/api/requests/{pk}/", None),
            ("post", f"/api/requests/{pk}/submit/", None),
        ]
        for method, url, data in calls:
            with self.subTest(method=method, url=url):
                self.assertEqual(getattr(self.adm, method)(url, data, format="json").status_code, 403)
        request = TravelRequest.objects.get(pk=pk)
        self.assertEqual(request.status, TravelRequest.STATUS_DRAFT)
        self.assertEqual(request.purpose, "Spotkanie z klientem")

    def test_I21_administrator_nie_wypelnia_rozliczenia(self):
        pk = self.approved_domestic_request()
        base = f"/api/requests/{pk}/settlement/"
        calls = [
            ("get", base, None),
            ("put", base, self.domestic_settlement()),
            ("post", f"{base}preview/", self.domestic_settlement()),
            ("post", f"{base}submit/", self.domestic_settlement()),
        ]
        for method, url, data in calls:
            with self.subTest(method=method, url=url):
                self.assertEqual(getattr(self.adm, method)(url, data, format="json").status_code, 403)
        self.assertFalse(Settlement.objects.filter(request_id=pk).exists())

    def test_I22_anulowanie_zaakceptowanej_delegacji(self):
        pk = self.approved_domestic_request()
        response = self.adm.post(f"/api/requests/{pk}/cancel/", {"reason": "Wyjazd odwołany"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(TravelRequest.objects.get(pk=pk).status, TravelRequest.STATUS_CANCELLED)


class KontaTest(ApiTestCase):
    def test_I23_utworzenie_konta(self):
        for role in (ROLE_EMPLOYEE, ROLE_ADMIN):
            with self.subTest(role=role):
                response = self.adm.post(
                    "/api/admin/users/",
                    {"first_name": "Anna", "last_name": "Nowak", "role": role, "password": "Delegacja-2026"},
                    format="json",
                )
                self.assertEqual(response.status_code, 201, response.data)
                self.assertEqual(get_role(User.objects.get(pk=response.data["id"])), role)

    def test_I24_rola_nie_zmienia_sie_po_utworzeniu(self):
        cases = ((self.employee, ROLE_EMPLOYEE, ROLE_ADMIN), (self.admin, ROLE_ADMIN, ROLE_EMPLOYEE))
        for user, current, requested in cases:
            with self.subTest(user=user.username):
                response = self.adm.patch(f"/api/admin/users/{user.pk}/", {"role": requested}, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIn("role", response.data)
                user.refresh_from_db()
                self.assertEqual(get_role(user), current)

    def test_I25_edycja_danych_i_blokada_konta(self):
        response = self.adm.patch(
            f"/api/admin/users/{self.other_employee.pk}/",
            {"first_name": "Janusz", "last_name": "Kowalski", "is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.other_employee.refresh_from_db()
        self.assertEqual(self.other_employee.first_name, "Janusz")
        self.assertFalse(self.other_employee.is_active)


def convert(amount: str, code: str, spent_on: str) -> tuple[str, dict]:
    data, snapshots = prepare_calculation_input({
        "segments": [{"type": "domestic", "other_expenses": [
            {"amount": amount, "currency": code, "expense_date": spent_on},
        ]}],
    })
    return data["segments"][0]["other_expenses"][0], snapshots[0]


EUR_CALENDAR = {
    ("A", "EUR"): {
        "2026-10-22": 4.2400, "2026-10-23": 4.2537, "2026-10-26": 4.3000,
        "2026-11-09": 4.2400, "2026-11-10": 4.2537, "2026-11-12": 4.3000,
    },
    ("B", "MNT"): {"2026-10-21": 0.0011},
}


class IntegracjaNBPTest(ApiTestCase):
    def test_I14_kurs_sprzed_weekendu(self):
        with FakeNBP(EUR_CALENDAR).patch():
            amount, used = convert("100.00", "EUR", "2026-10-26")
        self.assertEqual(used["rate_date"], "2026-10-23")
        self.assertEqual(amount, "425.37")

    def test_I15_kurs_sprzed_swieta(self):
        with FakeNBP(EUR_CALENDAR).patch():
            amount, used = convert("33.33", "EUR", "2026-11-12")
        self.assertEqual(used["rate_date"], "2026-11-10")
        self.assertEqual(amount, "141.78")

    def test_I16_waluta_z_tabeli_B(self):
        with FakeNBP(EUR_CALENDAR).patch():
            _, used = convert("1000.00", "MNT", "2026-10-26")
        self.assertEqual(used["table"], "B")
        self.assertEqual(used["rate_date"], "2026-10-21")

    def test_I17_kurs_z_bazy_przy_ponownym_uzyciu(self):
        nbp = FakeNBP(EUR_CALENDAR)
        with nbp.patch():
            convert("100.00", "EUR", "2026-10-26")
            calls = nbp.calls
            amount, _ = convert("100.00", "EUR", "2026-10-26")
        self.assertEqual(nbp.calls, calls)
        self.assertEqual(amount, "425.37")
        self.assertEqual(NbpRate.objects.filter(currency="EUR", expense_date="2026-10-26").count(), 1)

    def test_I18_nbp_niedostepny(self):
        pk = self.approved_domestic_request()
        form = self.domestic_settlement()
        form["lodging"] = [
            {"hotel": "Hotel", "amount": "100.00", "currency": "EUR", "nights": 1, "expense_date": "2026-03-03"}
        ]
        with FakeNBP({}, down=True).patch():
            response = self.emp.post(f"/api/requests/{pk}/settlement/submit/", form, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertIn("NBP", str(response.data["detail"]))
        self.assertFalse(
            Settlement.objects.filter(request_id=pk, status=Settlement.STATUS_SUBMITTED).exists()
        )
