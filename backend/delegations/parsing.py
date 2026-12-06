from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from django.utils.dateparse import parse_datetime

ZERO = Decimal("0")


def read_text(data, field: str, errors: dict, *, required=False, max_length=None) -> str:
    value = data.get(field)
    value = "" if value is None else str(value).strip()
    if required and not value:
        errors[field] = "To pole jest wymagane."
    elif max_length and len(value) > max_length:
        errors[field] = f"Maksymalnie {max_length} znaków."
    return value


def read_decimal(data, field: str, errors: dict, *, default: str = "0", places: int = 2) -> Decimal:
    raw = data.get(field)
    if raw is None or raw == "":
        raw = default
    try:
        value = Decimal(str(raw).replace(",", "."))
    except (InvalidOperation, TypeError, ValueError):
        errors[field] = "Podaj poprawną liczbę."
        return ZERO
    if not value.is_finite() or value < 0:
        errors[field] = "Wartość nie może być ujemna."
        return ZERO
    if value >= Decimal("10000000"):
        errors[field] = "Wartość jest zbyt duża."
        return ZERO
    return value.quantize(Decimal(1).scaleb(-places))


def read_choice(data, field: str, choices, errors: dict, *, default: str) -> str:
    value = data.get(field) or default
    if value not in {key for key, _ in choices}:
        errors[field] = "Niepoprawna wartość."
        return default
    return value


def read_datetime(data, field: str, errors: dict) -> datetime | None:
    raw = data.get(field)
    if not raw or not isinstance(raw, str):
        errors[field] = "Podaj datę i godzinę."
        return None
    value = parse_moment(raw)
    if value is None:
        errors[field] = "Niepoprawna data lub godzina."
    return value


def parse_moment(value) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        parsed = parse_datetime(value)
    except ValueError:
        return None
    if parsed is not None and timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed)
    return parsed
