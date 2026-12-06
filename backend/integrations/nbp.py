from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import requests


NBP_API_URL = "https://api.nbp.pl/api"
NBP_TABLES = ("A", "B")

LOOKBACK_DAYS = 14

REQUEST_TIMEOUT_SECONDS = 10


class NBPError(Exception):
    pass


class NBPConnectionError(NBPError):
    pass


class NBPNoRateError(NBPError):
    pass


def normalize_currency_code(currency_code: str) -> str:
    if not isinstance(currency_code, str) or not currency_code.strip():
        raise ValueError("Kod waluty nie może być pusty.")

    code = currency_code.strip().upper()

    if len(code) != 3 or not code.isalpha():
        raise ValueError("Kod waluty musi mieć 3 litery, np. EUR, USD, CZK.")

    return code


def _request_json(url: str) -> Any:
    try:
        response = requests.get(
            url,
            headers={"Accept": "application/json"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise NBPConnectionError(
            "Nie udało się połączyć z API NBP."
        ) from exc

    if response.status_code == 404:
        return None

    try:
        response.raise_for_status()
    except requests.RequestException as exc:
        raise NBPConnectionError(
            f"API NBP zwróciło błąd HTTP {response.status_code}."
        ) from exc

    return response.json()


def get_available_currencies() -> list[dict[str, str | None]]:
    currencies: list[dict[str, str | None]] = [
        {
            "code": "PLN",
            "name": "polski złoty",
            "table": None,
        }
    ]
    seen_codes = {"PLN"}

    for table in NBP_TABLES:
        url = f"{NBP_API_URL}/exchangerates/tables/{table.lower()}/?format=json"
        data = _request_json(url)
        if not data:
            continue

        for item in data[0]["rates"]:
            code = item["code"]
            if code in seen_codes:
                continue
            currencies.append(
                {
                    "code": code,
                    "name": item["currency"],
                    "table": table,
                }
            )
            seen_codes.add(code)

    if len(currencies) == 1:
        raise NBPNoRateError("NBP nie zwrócił aktualnych tabel kursów A ani B.")

    return currencies


def _fetch_rate_series(
    currency_code: str,
    start_date: date,
    end_date: date,
    table: str,
) -> list[dict[str, Any]]:
    url = (
        f"{NBP_API_URL}/exchangerates/rates/{table.lower()}/"
        f"{currency_code}/"
        f"{start_date.isoformat()}/"
        f"{end_date.isoformat()}/"
        f"?format=json"
    )
    data = _request_json(url)
    rates = data.get("rates", []) if data else []
    return sorted(rates, key=lambda item: item["effectiveDate"])


def pln_rate() -> dict[str, Any]:
    return {
        "currency": "PLN",
        "rate": Decimal("1.0"),
        "rate_date": None,
        "table_number": None,
        "table": None,
    }


def get_rate_for_date(
    currency_code: str,
    operation_date: date,
) -> dict[str, Any]:
    code = normalize_currency_code(currency_code)

    if code == "PLN":
        return pln_rate()

    search_end = operation_date - timedelta(days=1)
    search_start = search_end - timedelta(days=LOOKBACK_DAYS)

    for table in NBP_TABLES:
        rates = _fetch_rate_series(code, search_start, search_end, table)
        if rates:
            latest = rates[-1]
            return {
                "currency": code,
                "rate": Decimal(str(latest["mid"])),
                "rate_date": date.fromisoformat(latest["effectiveDate"]),
                "table_number": latest["no"],
                "table": table,
            }

    raise NBPNoRateError(
        f"Nie znaleziono kursu NBP dla {code} "
        f"sprzed dnia {operation_date.isoformat()}."
    )
