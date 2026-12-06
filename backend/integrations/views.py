from decimal import Decimal, InvalidOperation

from django.core.cache import cache
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from accounts.permissions import IsAdminRole

from .models import CountryAllowance
from .nbp import NBPError, get_available_currencies
from .serializers import serialize_allowance


def _amount(data, field: str) -> Decimal:
    try:
        value = Decimal(str(data.get(field)))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError({field: "Podaj poprawną kwotę."})
    if not value.is_finite() or value < 0:
        raise ValidationError({field: "Kwota nie może być ujemna."})
    return value


def _apply_allowance_data(row: CountryAllowance, data) -> None:
    name = str(data.get("country_name") or "").strip()
    currency = str(data.get("currency") or "").strip().upper()
    if not name:
        raise ValidationError({"country_name": "Podaj nazwę kraju."})
    if len(currency) != 3 or not currency.isalpha():
        raise ValidationError({"currency": "Kod waluty musi mieć 3 litery, np. EUR."})
    duplicate = CountryAllowance.objects.filter(country_name__iexact=name)
    if row.pk:
        duplicate = duplicate.exclude(pk=row.pk)
    if duplicate.exists():
        raise ValidationError({"country_name": "Stawka dla tego kraju już istnieje."})
    row.country_name = name
    row.currency = currency
    row.daily_allowance = _amount(data, "daily_allowance")
    row.lodging_limit = _amount(data, "lodging_limit")
    row.is_active = bool(data.get("is_active", True))


CURRENCIES_CACHE_KEY = "nbp-currencies"
CURRENCIES_LAST_KEY = "nbp-currencies-last"
CURRENCIES_TTL = 12 * 60 * 60


def _fallback_currencies() -> list[dict]:
    codes = sorted(set(CountryAllowance.objects.filter(is_active=True).values_list("currency", flat=True)) - {"PLN"})
    return [{"code": "PLN", "name": "polski złoty", "table": None}] + [
        {"code": code, "name": code, "table": None} for code in codes
    ]


@api_view(["GET"])
def currencies(request):
    cached = cache.get(CURRENCIES_CACHE_KEY)
    if cached:
        return Response(cached)
    try:
        rows = get_available_currencies()
    except NBPError:
        return Response(cache.get(CURRENCIES_LAST_KEY) or _fallback_currencies())
    cache.set(CURRENCIES_CACHE_KEY, rows, CURRENCIES_TTL)
    cache.set(CURRENCIES_LAST_KEY, rows, None)
    return Response(rows)


@api_view(["GET", "POST"])
def country_allowances(request):
    is_admin = IsAdminRole().has_permission(request, None)
    if request.method == "POST":
        if not is_admin:
            raise PermissionDenied(IsAdminRole.message)
        row = CountryAllowance()
        _apply_allowance_data(row, request.data)
        row.save()
        return Response(serialize_allowance(row), status=status.HTTP_201_CREATED)

    rows = CountryAllowance.objects.all()
    if not (is_admin and request.query_params.get("all") == "1"):
        rows = rows.filter(is_active=True)
    return Response([serialize_allowance(row) for row in rows])


@api_view(["PUT", "DELETE"])
@permission_classes([IsAdminRole])
def country_allowance_detail(request, pk):
    row = get_object_or_404(CountryAllowance, pk=pk)
    if request.method == "DELETE":
        row.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    _apply_allowance_data(row, request.data)
    row.save()
    return Response(serialize_allowance(row))
