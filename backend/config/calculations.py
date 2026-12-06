from __future__ import annotations

import math
from datetime import datetime
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, Mapping, Sequence

HOURS_PER_DAY = 24

MEALS = ("breakfast", "lunch", "dinner")

VEHICLES = ("car_up_to_900", "car_over_900", "motorcycle", "moped")

SEGMENT_DOMESTIC = "domestic"
SEGMENT_FOREIGN = "foreign"
MODE_DOCUMENTS = "documents"
MODE_FLAT = "flat"
TRANSPORT_DOCUMENTS = "documents"
TRANSPORT_SEPARATE_RULES = "separate_rules"

COMPONENTS = ("D_kr", "D_zag", "P", "K_kr", "K_zag", "N_kr", "N_zag", "W_kr", "W_zag")

def day_counts(t: Fraction) -> tuple[int, int, Fraction]:
    q = math.ceil(t / HOURS_PER_DAY)
    n = math.floor(t / HOURS_PER_DAY)
    r = t - HOURS_PER_DAY * n
    return q, n, r

def domestic_diet_factor(j: int, n: int, r: Fraction) -> Fraction:
    if j <= n:
        return Fraction(1)
    if n == 0:
        if r < 8:
            return Fraction(0)
        if r <= 12:
            return Fraction(1, 2)
        return Fraction(1)
    if r <= 8:
        return Fraction(1, 2)
    return Fraction(1)


def domestic_diet(d_kr: Fraction, a: Sequence[Fraction], m: Sequence[Sequence[int]]) -> Fraction:
    return d_kr * sum(
        (
            max(
                Fraction(0),
                a_j - Fraction(1, 4) * m_j[0] - Fraction(1, 2) * m_j[1] - Fraction(1, 4) * m_j[2],
            )
            for a_j, m_j in zip(a, m)
        ),
        Fraction(0),
    )


def foreign_diet_factor(j: int, n: int, r: Fraction) -> Fraction:
    if j <= n:
        return Fraction(1)
    if r <= 8:
        return Fraction(1, 3)
    if r <= 12:
        return Fraction(1, 2)
    return Fraction(1)


def foreign_diet(
    d_zag: Fraction,
    a: Sequence[Fraction],
    m: Sequence[Sequence[int]],
    delta: Sequence[int],
) -> Fraction:
    return d_zag * sum(
        (
            (1 - delta_j)
            * max(
                Fraction(1, 4) * a_j,
                a_j - Fraction(15, 100) * m_j[0] - Fraction(3, 10) * m_j[1] - Fraction(3, 10) * m_j[2],
            )
            + Fraction(1, 4) * delta_j
            for a_j, m_j, delta_j in zip(a, m, delta)
        ),
        Fraction(0),
    )


def _mileage(c: Sequence[Fraction], s: Sequence[Fraction]) -> Fraction:
    return sum((c_v * s_v for c_v, s_v in zip(c, s)), Fraction(0))


def transport_documents(
    p: Sequence[Fraction], delta: int, c: Sequence[Fraction], s: Sequence[Fraction]
) -> Fraction:
    return sum(p, Fraction(0)) + delta * _mileage(c, s)


def transport_separate_rules(delta: int, c: Sequence[Fraction], s: Sequence[Fraction]) -> Fraction:
    return delta * _mileage(c, s)


def domestic_local_transport_documents(k: Sequence[Fraction]) -> Fraction:
    return sum(k, Fraction(0))


def domestic_local_transport_flat(d_kr: Fraction, delta: Sequence[int]) -> Fraction:
    return Fraction(2, 10) * d_kr * sum(delta)


def foreign_local_transport(d_zag: Fraction, delta: Sequence[int], u: int) -> Fraction:
    return d_zag * (Fraction(1, 10) * sum(delta) + Fraction(1, 2) * u)


def _lodging_invoices(
    h: Sequence[Fraction], l: Sequence[int], delta_i: Sequence[int], limit_per_night: Fraction
) -> Fraction:
    return sum(
        (d_i * h_i + (1 - d_i) * min(h_i, limit_per_night * l_i) for h_i, l_i, d_i in zip(h, l, delta_i)),
        Fraction(0),
    )


def domestic_lodging_flat(d_kr: Fraction, delta_j: Sequence[int]) -> Fraction:
    return Fraction(3, 2) * d_kr * sum(delta_j)


def domestic_lodging_documents(
    h: Sequence[Fraction],
    l: Sequence[int],
    delta_i: Sequence[int],
    d_kr: Fraction,
    delta_j: Sequence[int],
) -> Fraction:
    return _lodging_invoices(h, l, delta_i, 20 * d_kr) + domestic_lodging_flat(d_kr, delta_j)


def foreign_lodging_flat(limit: Fraction, delta_j: Sequence[int]) -> Fraction:
    return Fraction(1, 4) * limit * sum(delta_j)


def foreign_lodging_documents(
    h: Sequence[Fraction],
    l: Sequence[int],
    delta_i: Sequence[int],
    limit: Fraction,
    delta_j: Sequence[int],
) -> Fraction:
    return _lodging_invoices(h, l, delta_i, limit) + foreign_lodging_flat(limit, delta_j)


def domestic_other_expenses(w: Sequence[Fraction]) -> Fraction:
    return sum(w, Fraction(0))


def foreign_other_expenses(w: Sequence[Fraction]) -> Fraction:
    return sum(w, Fraction(0))


def round_money(value: Fraction) -> Decimal:
    cents = math.floor(value * 100 + Fraction(1, 2))
    return (Decimal(cents) / 100).quantize(Decimal("0.01"))


def _exact_str(value: Fraction) -> str:
    denominator = value.denominator
    for factor in (2, 5):
        while denominator % factor == 0:
            denominator //= factor
    if denominator != 1:
        return f"{value.numerator}/{value.denominator}"
    text = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _mapping(value: Any, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{name}: wymagany obiekt.")
    return value


def _list(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{name}: wymagana lista.")
    return value


def _check_keys(mapping: Mapping[str, Any], allowed: Sequence[str], name: str) -> None:
    unknown = sorted(set(mapping) - set(allowed))
    if unknown:
        raise ValueError(f"{name}: nieznane pole: {', '.join(unknown)}.")


def _number(value: Any, name: str) -> Fraction:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{name}: wymagana liczba nieujemna.")
    try:
        number = Decimal(str(value).strip().replace(",", "."))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name}: niepoprawna liczba.") from exc
    if not number.is_finite() or number < 0:
        raise ValueError(f"{name}: wymagana liczba nieujemna.")
    return Fraction(number)


def _indicator(value: Any, name: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"{name}: wymagana wartość true/false albo 0/1.")


def _count(value: Any, name: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name}: wymagana liczba całkowita nie mniejsza niż {minimum}.")
    return value


def _choice(value: Any, allowed: Sequence[str], name: str) -> str:
    if value not in allowed:
        raise ValueError(f"{name}: dozwolone wartości: {', '.join(allowed)}.")
    return value


def _item_amount(item: Any, name: str, extra_keys: Sequence[str] = ()) -> Fraction:
    if not isinstance(item, Mapping):
        return _number(item, name)
    _check_keys(item, ("description", "amount", *extra_keys), name)
    description = item.get("description", "")
    if not isinstance(description, str):
        raise ValueError(f"{name}.description: wymagany tekst.")
    return _number(item.get("amount"), f"{name}.amount")


def _amounts(value: Any, name: str) -> list[Fraction]:
    return [_item_amount(item, f"{name}[{i}]") for i, item in enumerate(_list(value, name))]


def _duration(segment: Mapping[str, Any], name: str) -> Fraction:
    has_hours = "duration_hours" in segment
    has_dates = "start" in segment or "end" in segment
    if has_hours == has_dates:
        raise ValueError(f"{name}: podaj duration_hours albo parę start i end.")
    if has_hours:
        return _number(segment["duration_hours"], f"{name}.duration_hours")
    try:
        start = datetime.fromisoformat(segment["start"])
        end = datetime.fromisoformat(segment["end"])
        delta = end - start
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"{name}: niepoprawne start/end (wymagany format ISO 8601).") from exc
    microseconds = (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds
    if microseconds < 0:
        raise ValueError(f"{name}: end nie może być wcześniejsze niż start.")
    return Fraction(microseconds, 3_600_000_000)


def _meals(day: Mapping[str, Any], name: str) -> tuple[int, int, int]:
    meals = _mapping(day.get("meals", {}), f"{name}.meals")
    _check_keys(meals, MEALS, f"{name}.meals")
    return tuple(_indicator(meals.get(meal, False), f"{name}.meals.{meal}") for meal in MEALS)


_DOMESTIC_DAY_KEYS = ("meals", "local_transport_eligible", "lodging_eligible")
_FOREIGN_DAY_KEYS = ("meals", "local_transport_eligible", "lodging_eligible", "hospital")
_SEGMENT_KEYS_COMMON = (
    "type", "duration_hours", "start", "end", "rate", "days", "lodging_invoices", "other_expenses",
)
_DOMESTIC_KEYS = (*_SEGMENT_KEYS_COMMON, "local_transport_mode", "local_transport_costs")
_FOREIGN_KEYS = (
    *_SEGMENT_KEYS_COMMON, "lodging_limit", "terminal_transfers",
)


def _read_days(segment: Mapping[str, Any], name: str, q: int, allowed_keys: Sequence[str]) -> list[Mapping[str, Any]]:
    days = _list(segment.get("days"), f"{name}.days")
    if len(days) != q:
        raise ValueError(f"{name}.days: oczekiwano {q} dób rozliczeniowych (q), otrzymano {len(days)}.")
    result = []
    for index, raw in enumerate(days):
        day = _mapping(raw, f"{name}.days[{index}]")
        _check_keys(day, allowed_keys, f"{name}.days[{index}]")
        result.append(day)
    return result


def _day_indicators(days: Sequence[Mapping[str, Any]], key: str, name: str) -> list[int]:
    return [_indicator(day.get(key, False), f"{name}.days[{j}].{key}") for j, day in enumerate(days)]


def _lodging_invoices_input(
    segment: Mapping[str, Any], name: str
) -> tuple[list[Fraction], list[int], list[int]]:
    name = f"{name}.lodging_invoices"
    h, l, delta_i = [], [], []
    for index, raw in enumerate(_list(segment.get("lodging_invoices", []), name)):
        path = f"{name}[{index}]"
        invoice = _mapping(raw, path)
        h.append(_item_amount(invoice, path, extra_keys=("nights", "over_limit_approved")))
        l.append(_count(invoice.get("nights"), f"{path}.nights", minimum=1))
        delta_i.append(
            _indicator(invoice.get("over_limit_approved", False), f"{path}.over_limit_approved")
        )
    return h, l, delta_i


def _segment_summary(kind: str, t: Fraction, q: int, n: int, r: Fraction, a: Sequence[Fraction]) -> dict[str, Any]:
    return {
        "type": kind,
        "t_hours": _exact_str(t),
        "q": q,
        "n": n,
        "r_hours": _exact_str(r),
        "days": [{"day": j, "a_j": _exact_str(a_j)} for j, a_j in enumerate(a, start=1)],
    }


def _domestic(segment: Mapping[str, Any], name: str) -> tuple[dict[str, Fraction], dict[str, Any]]:
    _check_keys(segment, _DOMESTIC_KEYS, name)
    t = _duration(segment, name)
    q, n, r = day_counts(t)
    d_kr = _number(segment.get("rate"), f"{name}.rate")
    days = _read_days(segment, name, q, _DOMESTIC_DAY_KEYS)

    a = [domestic_diet_factor(j, n, r) for j in range(1, q + 1)]
    m = [_meals(day, f"{name}.days[{j}]") for j, day in enumerate(days)]

    local_mode = _choice(
        segment.get("local_transport_mode", MODE_DOCUMENTS),
        (MODE_DOCUMENTS, MODE_FLAT),
        f"{name}.local_transport_mode",
    )
    k = _amounts(segment.get("local_transport_costs", []), f"{name}.local_transport_costs")
    local_eligible = _day_indicators(days, "local_transport_eligible", name)
    if local_mode == MODE_DOCUMENTS:
        if any(local_eligible):
            raise ValueError(f"{name}.days[].local_transport_eligible: dotyczy tylko ryczałtu na dojazdy.")
        k_kr = domestic_local_transport_documents(k)
    else:
        if k:
            raise ValueError(
                f"{name}.local_transport_costs: dotyczy tylko rozliczenia na podstawie dokumentów."
            )
        k_kr = domestic_local_transport_flat(d_kr, local_eligible)

    h, l, delta_i = _lodging_invoices_input(segment, name)
    lodging_eligible = _day_indicators(days, "lodging_eligible", name)
    if h:
        n_kr = domestic_lodging_documents(h, l, delta_i, d_kr, lodging_eligible)
    else:
        n_kr = domestic_lodging_flat(d_kr, lodging_eligible)

    w = _amounts(segment.get("other_expenses", []), f"{name}.other_expenses")
    components = {
        "D_kr": domestic_diet(d_kr, a, m),
        "K_kr": k_kr,
        "N_kr": n_kr,
        "W_kr": domestic_other_expenses(w),
    }
    return components, _segment_summary(SEGMENT_DOMESTIC, t, q, n, r, a)


def _foreign(segment: Mapping[str, Any], name: str) -> tuple[dict[str, Fraction], dict[str, Any]]:
    _check_keys(segment, _FOREIGN_KEYS, name)
    t = _duration(segment, name)
    q, n, r = day_counts(t)
    d_zag = _number(segment.get("rate"), f"{name}.rate")
    limit = _number(segment.get("lodging_limit"), f"{name}.lodging_limit")
    days = _read_days(segment, name, q, _FOREIGN_DAY_KEYS)

    a = [foreign_diet_factor(j, n, r) for j in range(1, q + 1)]
    m = [_meals(day, f"{name}.days[{j}]") for j, day in enumerate(days)]
    hospital = _day_indicators(days, "hospital", name)

    local_eligible = _day_indicators(days, "local_transport_eligible", name)
    u = _count(segment.get("terminal_transfers", 0), f"{name}.terminal_transfers")

    h, l, delta_i = _lodging_invoices_input(segment, name)
    lodging_eligible = _day_indicators(days, "lodging_eligible", name)
    if h:
        n_zag = foreign_lodging_documents(h, l, delta_i, limit, lodging_eligible)
    else:
        n_zag = foreign_lodging_flat(limit, lodging_eligible)

    w = _amounts(segment.get("other_expenses", []), f"{name}.other_expenses")
    components = {
        "D_zag": foreign_diet(d_zag, a, m, hospital),
        "K_zag": foreign_local_transport(d_zag, local_eligible, u),
        "N_zag": n_zag,
        "W_zag": foreign_other_expenses(w),
    }
    return components, _segment_summary(SEGMENT_FOREIGN, t, q, n, r, a)


def _transport(raw: Any) -> Fraction:
    name = "transport"
    transport = _mapping(raw, name)
    _check_keys(transport, ("mode", "tickets", "private_vehicle", "vehicles"), name)
    mode = _choice(
        transport.get("mode", TRANSPORT_DOCUMENTS),
        (TRANSPORT_DOCUMENTS, TRANSPORT_SEPARATE_RULES),
        f"{name}.mode",
    )
    p = _amounts(transport.get("tickets", []), f"{name}.tickets")
    delta = _indicator(transport.get("private_vehicle", False), f"{name}.private_vehicle")

    vehicles = _mapping(transport.get("vehicles", {}), f"{name}.vehicles")
    _check_keys(vehicles, VEHICLES, f"{name}.vehicles")
    c, s = [], []
    for vehicle in VEHICLES:
        path = f"{name}.vehicles.{vehicle}"
        item = _mapping(vehicles.get(vehicle, {}), path)
        _check_keys(item, ("distance_km", "rate_per_km", "max_rate_per_km"), path)
        s_v = _number(item.get("distance_km", 0), f"{path}.distance_km")
        c_v = _number(item.get("rate_per_km", 0), f"{path}.rate_per_km")
        c_max = _number(item.get("max_rate_per_km", 0), f"{path}.max_rate_per_km")
        if c_v > c_max:
            raise ValueError(f"{path}.rate_per_km: stawka c_v nie może przekraczać max_rate_per_km (c_max,v).")
        c.append(c_v)
        s.append(s_v)

    if mode == TRANSPORT_DOCUMENTS:
        return transport_documents(p, delta, c, s)
    if p:
        raise ValueError(f"{name}.tickets: wzór (3.14) nie obejmuje biletów - użyj wariantu documents.")
    return transport_separate_rules(delta, c, s)


def calculate_settlement(data: Mapping[str, Any]) -> dict[str, Any]:
    root = _mapping(data, "dane")
    _check_keys(root, ("segments", "transport", "advance"), "dane")
    segments = _list(root.get("segments"), "segments")
    if not segments:
        raise ValueError("segments: podaj co najmniej jeden odcinek podróży.")

    exact: dict[str, Fraction] = {key: Fraction(0) for key in COMPONENTS}
    summaries = []
    for index, raw in enumerate(segments):
        name = f"segments[{index}]"
        segment = _mapping(raw, name)
        kind = _choice(segment.get("type"), (SEGMENT_DOMESTIC, SEGMENT_FOREIGN), f"{name}.type")
        components, summary = (_domestic if kind == SEGMENT_DOMESTIC else _foreign)(segment, name)
        for key, value in components.items():
            exact[key] += value
        summaries.append(summary)
    exact["P"] = _transport(root.get("transport") or {})

    amounts = {key: round_money(value) for key, value in exact.items()}
    amounts["D"] = amounts["D_kr"] + amounts["D_zag"]
    amounts["K"] = amounts["K_kr"] + amounts["K_zag"]
    amounts["N"] = amounts["N_kr"] + amounts["N_zag"]
    amounts["W"] = amounts["W_kr"] + amounts["W_zag"]
    amounts["C"] = amounts["D"] + amounts["P"] + amounts["K"] + amounts["N"] + amounts["W"]
    amounts["Z"] = round_money(_number(root.get("advance", 0), "advance"))
    amounts["R"] = amounts["C"] - amounts["Z"]

    if amounts["R"] > 0:
        balance_status = "to_pay_employee"
    elif amounts["R"] < 0:
        balance_status = "to_refund_employer"
    else:
        balance_status = "settled"

    order = ("D_kr", "D_zag", "D", "P", "K_kr", "K_zag", "K", "N_kr", "N_zag", "N", "W_kr", "W_zag", "W", "C", "Z", "R")
    return {
        "totals_pln": {key: str(amounts[key]) for key in order},
        "balance_status": balance_status,
        "segments": summaries,
    }
