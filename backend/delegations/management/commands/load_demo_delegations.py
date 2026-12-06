from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.management.commands.create_demo_users import DEMO_USERS
from delegations.models import Budget, TravelRequest

User = get_user_model()

BUDGETS = [
    {
        "name": "Wdrożenie systemu ERP",
        "kind": Budget.KIND_PROJECT,
        "client_name": "Przykładowa Firma sp. z o.o.",
        "client_location": "Warszawa",
    },
    {"name": "Szkolenia wewnętrzne", "kind": Budget.KIND_OWN},
]

PURPOSES = {
    "closed": "Spotkanie wdrożeniowe u klienta",
    "settlement": "Szkolenie w Poznaniu i spotkanie u klienta w Warszawie",
    "request": "Spotkanie z klientem w Opolu",
}


def moment(day, hour: int) -> str:
    return f"{day.isoformat()}T{hour:02d}:00"


class Command(BaseCommand):
    help = (
        "Dodaje przykładowe delegacje konta testowego pracownika: rozliczoną, z rozliczeniem czekającym "
        "na akceptację i z wnioskiem czekającym na akceptację (development)."
    )

    def handle(self, *args, **options):
        try:
            employee = User.objects.get(username=DEMO_USERS[0]["username"], is_staff=False)
            admin = User.objects.get(username=DEMO_USERS[1]["username"], is_staff=True)
        except User.DoesNotExist as exc:
            raise CommandError("Najpierw uruchom polecenie create_demo_users.") from exc

        if TravelRequest.objects.filter(owner=employee, purpose__in=PURPOSES.values()).exists():
            self.stdout.write("Pominięto: przykładowe delegacje już istnieją.")
            return

        self.employee_client = self._client(employee)
        self.admin_client = self._client(admin)
        try:
            with transaction.atomic():
                erp, training = (
                    Budget.objects.get_or_create(name=data["name"], defaults=data)[0] for data in BUDGETS
                )
                self._closed_delegation(erp, training)
                self._settlement_waiting(training, erp)
                self._request_waiting(erp)
        finally:
            self.employee_client.logout()
            self.admin_client.logout()

        self.stdout.write(self.style.SUCCESS("Gotowe: dodano 3 przykładowe delegacje."))

    def _client(self, user) -> APIClient:
        client = APIClient(SERVER_NAME="localhost")
        client.force_login(user)
        return client

    def _call(self, client, method: str, url: str, data=None):
        response = getattr(client, method)(f"/api{url}", data, format="json")
        if response.status_code >= 400:
            raise CommandError(f"{method.upper()} {url}: {response.status_code} {response.data}")
        return response.data

    def _create_and_approve(self, payload: dict, **consents) -> int:
        pk = self._call(self.employee_client, "post", "/requests/", payload)["id"]
        self._call(self.employee_client, "post", f"/requests/{pk}/submit/")
        self._call(self.admin_client, "post", f"/admin/requests/{pk}/decision/", {"decision": "approve", **consents})
        return pk

    def _closed_delegation(self, erp: Budget, training: Budget) -> None:
        first = timezone.localdate() - timedelta(days=30)
        second, last = first + timedelta(days=1), first + timedelta(days=2)
        start, end = moment(first, 6), moment(last, 19)
        pk = self._create_and_approve({
            "purpose": PURPOSES["closed"],
            "departure_city": "Wrocław",
            "destination_city": "Warszawa",
            "trip_type": "domestic",
            "planned_start": start,
            "planned_end": end,
            "stages": [
                {"city": "Warszawa", "budget_id": erp.pk, "start": moment(first, 10), "end": moment(second, 15),
                 "lodging": True, "lodging_mode": "invoice", "planned_lodging_cost": "450.00"},
                {"city": "Łódź", "budget_id": training.pk, "start": moment(second, 17), "end": moment(last, 15),
                 "lodging": True, "lodging_mode": "invoice", "planned_lodging_cost": "320.00"},
            ],
            "transport_mode": "public",
            "planned_transport_cost": "320.00",
            "local_transport_mode": "documented",
            "advance_amount": "500.00",
        }, local_transport_documents_approved=True)
        self._call(self.employee_client, "post", f"/requests/{pk}/settlement/submit/", {
            "start": start,
            "end": end,
            "days": [{"lunch": True}, {}, {}],
            "tickets": [
                {"from": "Wrocław", "to": "Warszawa", "amount": "150.00", "expense_date": first.isoformat()},
                {"from": "Warszawa", "to": "Łódź", "amount": "60.00", "expense_date": second.isoformat()},
                {"from": "Łódź", "to": "Wrocław", "amount": "110.00", "expense_date": last.isoformat()},
            ],
            "local_transport": [
                {"description": "Bilet komunikacji miejskiej", "amount": "6.00", "expense_date": first.isoformat()},
                {"description": "Bilet komunikacji miejskiej", "amount": "4.60", "expense_date": second.isoformat()},
            ],
            "lodging": [
                {"hotel": "Hotel Warszawa", "amount": "450.00", "nights": 1, "expense_date": second.isoformat(),
                 "check_in": first.isoformat(), "check_out": second.isoformat()},
                {"hotel": "Hotel Łódź", "amount": "320.00", "nights": 1, "expense_date": last.isoformat(),
                 "check_in": second.isoformat(), "check_out": last.isoformat()},
            ],
        })
        self._call(self.admin_client, "post", f"/admin/settlements/{pk}/decision/", {"decision": "approve"})

    def _settlement_waiting(self, training: Budget, erp: Budget) -> None:
        first = timezone.localdate() - timedelta(days=12)
        second, last = first + timedelta(days=1), first + timedelta(days=2)
        start, end = moment(first, 6), moment(last, 18)
        pk = self._create_and_approve({
            "purpose": PURPOSES["settlement"],
            "departure_city": "Wrocław",
            "destination_city": "Poznań",
            "trip_type": "domestic",
            "planned_start": start,
            "planned_end": end,
            "stages": [
                {"city": "Poznań", "budget_id": training.pk, "start": moment(first, 9),
                 "end": moment(second, 15), "lodging": True, "lodging_mode": "flat"},
                {"city": "Warszawa", "budget_id": erp.pk, "start": moment(second, 19),
                 "end": moment(last, 14), "lodging": True, "lodging_mode": "flat"},
            ],
            "transport_mode": "public",
            "planned_transport_cost": "320.00",
            "local_transport_mode": "flat",
            "advance_amount": "200.00",
        })
        self._call(self.employee_client, "post", f"/requests/{pk}/settlement/submit/", {
            "start": start,
            "end": end,
            "tickets": [
                {"from": "Wrocław", "to": "Poznań", "amount": "90.00", "expense_date": first.isoformat()},
                {"from": "Poznań", "to": "Warszawa", "amount": "110.00", "expense_date": second.isoformat()},
                {"from": "Warszawa", "to": "Wrocław", "amount": "150.00", "expense_date": last.isoformat()},
            ],
            "local_transport_days": [True, True, True],
            "lodging_flat_days": [True, True, False],
        })

    def _request_waiting(self, budget: Budget) -> None:
        first = timezone.localdate() + timedelta(days=14)
        start, end = moment(first, 7), moment(first, 19)
        payload = {
            "purpose": PURPOSES["request"],
            "departure_city": "Wrocław",
            "destination_city": "Opole",
            "trip_type": "domestic",
            "planned_start": start,
            "planned_end": end,
            "stages": [{"city": "Opole", "budget_id": budget.pk, "lodging": False}],
            "transport_mode": "public",
            "planned_transport_cost": "60.00",
            "local_transport_mode": "documented",
            "advance_amount": "0.00",
        }
        pk = self._call(self.employee_client, "post", "/requests/", payload)["id"]
        self._call(self.employee_client, "post", f"/requests/{pk}/submit/")
