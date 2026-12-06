from decimal import Decimal

from django.core.management.base import BaseCommand

from integrations.models import CountryAllowance

DEMO_RATES = [
    ("Austria", "EUR", "57.00", "150.00"),
    ("Czechy", "EUR", "41.00", "120.00"),
    ("Francja", "EUR", "55.00", "200.00"),
    ("Hiszpania", "EUR", "50.00", "200.00"),
    ("Niemcy", "EUR", "49.00", "170.00"),
    ("Stany Zjednoczone", "USD", "59.00", "200.00"),
    ("Wielka Brytania", "GBP", "45.00", "220.00"),
    ("Włochy", "EUR", "53.00", "192.00"),
]


class Command(BaseCommand):
    help = "Dodaje przykładowe stawki diet zagranicznych (development)."

    def handle(self, *args, **options):
        for country, currency, allowance, limit in DEMO_RATES:
            _, created = CountryAllowance.objects.get_or_create(
                country_name=country,
                defaults={
                    "currency": currency,
                    "daily_allowance": Decimal(allowance),
                    "lodging_limit": Decimal(limit),
                },
            )
            action = "Dodano" if created else "Pominięto (już istnieje)"
            self.stdout.write(f"{action}: {country}")
        self.stdout.write(self.style.SUCCESS("Gotowe. Zweryfikuj stawki przed użyciem."))
