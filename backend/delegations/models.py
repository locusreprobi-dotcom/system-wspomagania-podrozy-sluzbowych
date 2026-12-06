from decimal import Decimal

from django.conf import settings
from django.db import models


class SystemSettings(models.Model):
    company_name = models.CharField("nazwa pracodawcy", max_length=200, blank=True)
    domestic_diet_rate = models.DecimalField(
        "dieta krajowa (PLN / doba)", max_digits=8, decimal_places=2, default=Decimal("45.00")
    )
    km_rate_car_small = models.DecimalField(
        "samochód do 900 cm³ (PLN / km)", max_digits=6, decimal_places=4, default=Decimal("0.89")
    )
    km_rate_car_large = models.DecimalField(
        "samochód powyżej 900 cm³ (PLN / km)", max_digits=6, decimal_places=4, default=Decimal("1.15")
    )
    km_rate_motorcycle = models.DecimalField(
        "motocykl (PLN / km)", max_digits=6, decimal_places=4, default=Decimal("0.69")
    )
    km_rate_moped = models.DecimalField(
        "motorower (PLN / km)", max_digits=6, decimal_places=4, default=Decimal("0.42")
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ustawienia systemu"
        verbose_name_plural = "ustawienia systemu"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "SystemSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def km_rate_for(self, vehicle_type: str) -> Decimal:
        return {
            TravelRequest.VEHICLE_CAR_SMALL: self.km_rate_car_small,
            TravelRequest.VEHICLE_CAR_LARGE: self.km_rate_car_large,
            TravelRequest.VEHICLE_MOTORCYCLE: self.km_rate_motorcycle,
            TravelRequest.VEHICLE_MOPED: self.km_rate_moped,
        }[vehicle_type]

    def __str__(self):
        return "Ustawienia systemu"


class Budget(models.Model):
    KIND_PROJECT = "project"
    KIND_OWN = "own"
    KIND_CHOICES = [(KIND_PROJECT, "Projekt dla klienta"), (KIND_OWN, "Budżet własny firmy")]

    name = models.CharField("nazwa budżetu", max_length=150, unique=True)
    kind = models.CharField("rodzaj", max_length=10, choices=KIND_CHOICES, default=KIND_PROJECT)
    client_name = models.CharField("klient", max_length=150, blank=True)
    client_location = models.CharField("lokalizacja klienta", max_length=150, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "budżet"
        verbose_name_plural = "budżety"

    def __str__(self):
        return self.name


class TravelRequest(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Roboczy"),
        (STATUS_SUBMITTED, "Oczekuje na akceptację"),
        (STATUS_APPROVED, "Zaakceptowany"),
        (STATUS_REJECTED, "Odrzucony"),
        (STATUS_CANCELLED, "Anulowany"),
    ]

    TRIP_DOMESTIC = "domestic"
    TRIP_FOREIGN = "foreign"
    TRIP_CHOICES = [(TRIP_DOMESTIC, "Krajowa"), (TRIP_FOREIGN, "Zagraniczna")]

    TRANSPORT_PUBLIC = "public"
    TRANSPORT_COMPANY_CAR = "company_car"
    TRANSPORT_PRIVATE_CAR = "private_car"
    TRANSPORT_CHOICES = [
        (TRANSPORT_PUBLIC, "Transport publiczny (pociąg, autobus, samolot)"),
        (TRANSPORT_COMPANY_CAR, "Samochód służbowy"),
        (TRANSPORT_PRIVATE_CAR, "Pojazd prywatny (kilometrówka)"),
    ]

    VEHICLE_CAR_SMALL = "car_small"
    VEHICLE_CAR_LARGE = "car_large"
    VEHICLE_MOTORCYCLE = "motorcycle"
    VEHICLE_MOPED = "moped"
    VEHICLE_CHOICES = [
        (VEHICLE_CAR_SMALL, "Samochód osobowy do 900 cm³"),
        (VEHICLE_CAR_LARGE, "Samochód osobowy powyżej 900 cm³"),
        (VEHICLE_MOTORCYCLE, "Motocykl"),
        (VEHICLE_MOPED, "Motorower"),
    ]

    LODGING_NONE = "none"
    LODGING_INVOICE = "invoice"
    LODGING_FLAT = "flat"
    LODGING_PROVIDED = "provided"
    LODGING_CHOICES = [
        (LODGING_NONE, "Bez noclegu"),
        (LODGING_INVOICE, "Rachunki lub ryczałt za noce bez rachunku"),
        (LODGING_FLAT, "Ryczałt za nocleg"),
        (LODGING_PROVIDED, "Nocleg zapewniony bezpłatnie"),
    ]

    LOCAL_NONE = "none"
    LOCAL_FLAT = "flat"
    LOCAL_DOCUMENTED = "documented"
    LOCAL_CHOICES = [
        (LOCAL_NONE, "Brak"),
        (LOCAL_FLAT, "Ryczałt na dojazdy"),
        (LOCAL_DOCUMENTED, "Według biletów"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="travel_requests"
    )
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    number = models.CharField("numer", max_length=20, blank=True, db_index=True)

    purpose = models.TextField("cel podróży")
    departure_city = models.CharField("miejscowość wyjazdu", max_length=120)
    return_city = models.CharField("miejscowość powrotu", max_length=120, blank=True)
    destination_city = models.CharField("miejscowość docelowa", max_length=120)
    trip_type = models.CharField(max_length=10, choices=TRIP_CHOICES, default=TRIP_DOMESTIC)

    country_name = models.CharField(max_length=100, blank=True)
    currency = models.CharField(max_length=3, default="PLN")
    daily_allowance = models.DecimalField(max_digits=12, decimal_places=2)
    lodging_limit = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    planned_start = models.DateTimeField()
    planned_end = models.DateTimeField()
    planned_border_out = models.DateTimeField(null=True, blank=True)
    planned_border_back = models.DateTimeField(null=True, blank=True)
    domestic_allowance = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    transport_mode = models.CharField(max_length=12, choices=TRANSPORT_CHOICES, default=TRANSPORT_PUBLIC)
    vehicle_type = models.CharField(max_length=12, choices=VEHICLE_CHOICES, blank=True)
    planned_distance_km = models.DecimalField(max_digits=9, decimal_places=2, default=Decimal("0"))
    planned_distance_legs = models.JSONField(default=list, blank=True)
    vehicle_registration = models.CharField("numer rejestracyjny", max_length=15, blank=True)
    km_rate = models.DecimalField(max_digits=6, decimal_places=4, default=Decimal("0"))

    lodging_mode = models.CharField(max_length=10, choices=LODGING_CHOICES, default=LODGING_NONE)
    lodging_over_limit_approved = models.BooleanField(default=False)
    private_vehicle_approved = models.BooleanField(default=False)
    local_transport_documents_approved = models.BooleanField(default=False)
    local_transport_mode = models.CharField(max_length=10, choices=LOCAL_CHOICES, default=LOCAL_NONE)

    meals_breakfast = models.BooleanField(default=False)
    meals_lunch = models.BooleanField(default=False)
    meals_dinner = models.BooleanField(default=False)

    advance_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    planned_transport_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    planned_lodging_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    planned_other_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    planned_other_items = models.JSONField(default=list, blank=True)
    estimate = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)

    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_travel_requests",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comment = models.TextField(blank=True)

    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cancelled_travel_requests",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "wniosek o delegację"
        verbose_name_plural = "wnioski o delegację"

    @property
    def is_foreign(self) -> bool:
        return self.trip_type == self.TRIP_FOREIGN

    @property
    def uses_vehicle(self) -> bool:
        return self.transport_mode in (self.TRANSPORT_COMPANY_CAR, self.TRANSPORT_PRIVATE_CAR)

    @property
    def is_editable(self) -> bool:
        return self.status in (self.STATUS_DRAFT, self.STATUS_REJECTED)

    def __str__(self):
        return f"{self.number or '-'} - {self.destination_city}"


class TripStage(models.Model):
    request = models.ForeignKey(TravelRequest, on_delete=models.CASCADE, related_name="stages")
    order = models.PositiveSmallIntegerField(default=0)
    city = models.CharField("miejscowość", max_length=120)
    start = models.DateTimeField()
    end = models.DateTimeField()
    budget = models.ForeignKey(Budget, on_delete=models.PROTECT, related_name="stages")

    country_name = models.CharField(max_length=100, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    daily_allowance = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    lodging_limit = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    border_in = models.DateTimeField(null=True, blank=True)

    lodging = models.BooleanField(default=False)
    lodging_mode = models.CharField(max_length=10, blank=True)
    planned_lodging_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    meals_breakfast = models.BooleanField(default=False)
    meals_lunch = models.BooleanField(default=False)
    meals_dinner = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "etap podróży"
        verbose_name_plural = "etapy podróży"

    def __str__(self):
        return f"{self.city} ({self.budget})"


class Settlement(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Robocze"),
        (STATUS_SUBMITTED, "Oczekuje na akceptację"),
        (STATUS_APPROVED, "Zaakceptowane"),
        (STATUS_REJECTED, "Odrzucone - do poprawy"),
    ]

    request = models.OneToOneField(TravelRequest, on_delete=models.CASCADE, related_name="settlement")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_DRAFT)

    actual_start = models.DateTimeField()
    actual_end = models.DateTimeField()

    form_data = models.JSONField(default=dict)
    input_data = models.JSONField(default=dict, blank=True)
    calculation_input = models.JSONField(default=dict, blank=True)
    fx_snapshot = models.JSONField(default=list, blank=True)
    result = models.JSONField(default=dict, blank=True)
    expense_assignments = models.JSONField(default=dict, blank=True)
    extra_budget_ids = models.JSONField(default=list, blank=True)

    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_settlements",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comment = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "rozliczenie delegacji"
        verbose_name_plural = "rozliczenia delegacji"

    @property
    def is_editable(self) -> bool:
        return self.status in (self.STATUS_DRAFT, self.STATUS_REJECTED)

    def __str__(self):
        return f"Rozliczenie {self.request.number}"
