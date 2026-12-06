from copy import deepcopy
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .rate_service import get_rate_for_expense


CENT = Decimal("0.01")

SEGMENT_ITEM_LISTS = ("local_transport_costs", "lodging_invoices", "other_expenses")
SEGMENT_INFO_FIELDS = ("country", "currency", "exchange_date", "label")
CURRENCY_FIELDS = ("currency", "expense_date")


def _amount(value) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError("Kwota wydatku musi być nieujemną liczbą.")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Niepoprawna kwota wydatku.") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError("Kwota wydatku musi być nieujemna i skończona.")
    return amount


def _expense_date(value) -> date:
    if not isinstance(value, str):
        raise ValueError("Data wydatku jest wymagana w formacie RRRR-MM-DD.")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(
            "Niepoprawna data wydatku. Użyj formatu RRRR-MM-DD."
        ) from exc
    if parsed.isoformat() != value:
        raise ValueError("Data wydatku musi mieć format RRRR-MM-DD.")
    if parsed > date.today():
        raise ValueError("Data wydatku nie może być z przyszłości.")
    return parsed


def _convert_amount(
    amount,
    currency,
    expense_date,
    snapshots: list[dict],
    category: str,
) -> str:
    value = _amount(amount)
    if not isinstance(currency, str) or not currency.strip():
        raise ValueError("Kod waluty jest wymagany.")
    code = currency.strip().upper()
    spent_on = _expense_date(expense_date)
    exchange = get_rate_for_expense(code, spent_on)
    converted = (value * exchange["rate"]).quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )
    snapshots.append(
        {
            "category": category,
            "currency": exchange["currency"],
            "expense_date": spent_on.isoformat(),
            "rate_date": (
                exchange["rate_date"].isoformat()
                if exchange["rate_date"]
                else None
            ),
            "table": exchange["table"],
            "table_number": exchange["table_number"],
            "rate": str(exchange["rate"]),
            "source_amount": str(value),
            "converted_amount_pln": str(converted),
        }
    )
    return str(converted)


def _to_pln(value, snapshots: list[dict], category: str):
    if not isinstance(value, dict) or not any(field in value for field in CURRENCY_FIELDS):
        return value
    try:
        converted = _convert_amount(
            value.get("amount"),
            value.get("currency", "PLN"),
            value.get("expense_date"),
            snapshots,
            category,
        )
    except (TypeError, ValueError, KeyError) as exc:
        raise ValueError(f"{category}: {exc}") from exc
    rest = {
        key: item
        for key, item in value.items()
        if key not in CURRENCY_FIELDS and key != "amount"
    }
    return {**rest, "amount": converted} if rest else converted


def _convert_list(container: dict, field: str, name: str, snapshots: list[dict]) -> None:
    items = container.get(field)
    if isinstance(items, list):
        container[field] = [
            _to_pln(item, snapshots, f"{name}.{field}[{index}]")
            for index, item in enumerate(items)
        ]


def _prepare_segment(segment: dict, name: str, snapshots: list[dict]) -> None:
    currency = segment.get("currency") or "PLN"
    exchange_date = segment.get("exchange_date")
    if (
        segment.get("type") == "foreign"
        and isinstance(currency, str)
        and currency.strip().upper() != "PLN"
    ):
        if not exchange_date:
            raise ValueError(
                f"{name}.exchange_date jest wymagana do przeliczenia diety."
            )
        for field in ("rate", "lodging_limit"):
            if field not in segment:
                raise ValueError(f"{name}.{field} jest wymagane.")
            segment[field] = _convert_amount(
                segment[field],
                currency,
                exchange_date,
                snapshots,
                f"{name}.{field}",
            )
    for field in SEGMENT_INFO_FIELDS:
        segment.pop(field, None)

    for field in SEGMENT_ITEM_LISTS:
        _convert_list(segment, field, name, snapshots)


def prepare_calculation_input(input_data: dict) -> tuple[dict, list[dict]]:
    if not isinstance(input_data, dict):
        raise ValueError("input_data musi być obiektem JSON.")

    payload = deepcopy(input_data)
    snapshots: list[dict] = []

    segments = payload.get("segments")
    if isinstance(segments, list):
        for index, segment in enumerate(segments):
            if isinstance(segment, dict):
                _prepare_segment(segment, f"segments[{index}]", snapshots)

    transport = payload.get("transport")
    if isinstance(transport, dict):
        _convert_list(transport, "tickets", "transport", snapshots)

    return payload, snapshots
