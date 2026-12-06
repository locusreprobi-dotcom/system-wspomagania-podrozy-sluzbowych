from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction

from django.utils import timezone

from config.allocation import (
    CATEGORIES,
    Stage,
    cost_objects_error,
    day_weights,
    night_weights,
    route_weights,
    split_by_weights,
    time_weights,
)
from config.calculations import domestic_lodging_documents, foreign_lodging_documents

from .budgets import serialize_budget
from .models import Budget, Settlement, TravelRequest
from .parsing import parse_moment
from .services import expense_rows

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
GROUP_CATEGORY = {"tickets": "P", "local_transport": "K", "lodging": "N", "other": "W"}
SOURCE_DECLARED = "declared"
SOURCE_DATE = "date"
SOURCE_EQUAL = "equal"
SOURCE_TIME = "time"
SOURCE_ROUTE = "route"
SOURCE_NIGHTS = "nights"
SOURCE_DAYS = "days"
SOURCE_MANUAL = "manual"
RULE_PREFIX = "rule:"
RULE_LABELS = {
    "D": "Dieta",
    "P": "Kilometrówka",
    "K": "Ryczałt na dojazdy",
    "N": "Ryczałt za nocleg",
    "W": "Inne należności",
}


def _money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _amount(item) -> Fraction:
    value = item.get("amount") if isinstance(item, dict) else item
    return Fraction(Decimal(str(value)))


def round_fraction(value: Fraction) -> Decimal:
    return (Decimal(value.numerator) / Decimal(value.denominator)).quantize(CENT, rounding=ROUND_HALF_UP)


def _percent_text(value: Fraction) -> str:
    if value.denominator == 1:
        return str(value.numerator)
    return format(round_fraction(value).normalize(), "f")


def item_amount(row: dict, calculation_input: dict) -> Decimal:
    try:
        if row["group"] == "tickets":
            return round_fraction(_amount(calculation_input["transport"]["tickets"][row["position"]]))
        segment = calculation_input["segments"][row["segment"]]
        if row["group"] == "local_transport":
            costs = segment.get("local_transport_costs") or []
            return round_fraction(_amount(costs[row["position"]])) if row["position"] < len(costs) else ZERO
        if row["group"] == "other":
            return round_fraction(_amount(segment["other_expenses"][row["position"]]))
        invoice = segment["lodging_invoices"][row["position"]]
        h = [_amount(invoice)]
        nights = [int(invoice.get("nights") or 1)]
        over_limit = [1 if invoice.get("over_limit_approved") else 0]
        rate = Fraction(Decimal(str(segment["rate"])))
        if segment["type"] == "foreign":
            limit = Fraction(Decimal(str(segment["lodging_limit"])))
            return round_fraction(foreign_lodging_documents(h, nights, over_limit, limit, []))
        return round_fraction(domestic_lodging_documents(h, nights, over_limit, rate, []))
    except (KeyError, IndexError, TypeError, InvalidOperation, ValueError):
        return ZERO


DAY = timedelta(days=1)


def _local_midnight(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time.min), timezone.get_current_timezone())


def _stage_seconds_on(stage: Stage, day: date) -> float:
    day_start = _local_midnight(day)
    return max(0.0, (min(stage.end, day_start + DAY) - max(stage.start, day_start)).total_seconds())


def _invoice_nights(row: dict) -> list[datetime]:
    try:
        check_in = date.fromisoformat(str(row.get("check_in")))
        check_out = date.fromisoformat(str(row.get("check_out")))
    except ValueError:
        return []
    return [_local_midnight(check_in + DAY * offset) for offset in range(1, (check_out - check_in).days + 1)]


def _percents(weights: dict) -> dict[int, Fraction]:
    total = sum(weights.values(), Fraction(0))
    return {budget_id: 100 * value / total for budget_id, value in weights.items() if value}


def _date_budgets(row: dict, stages: list[Stage]) -> list[int]:
    all_ids = list(dict.fromkeys(stage.cost_object for stage in stages))
    try:
        day = date.fromisoformat(str(row.get("expense_date")))
    except ValueError:
        return all_ids
    best = max(stages, key=lambda stage: _stage_seconds_on(stage, day))
    if _stage_seconds_on(best, day) <= 0:
        noon = _local_midnight(day) + timedelta(hours=12)
        best = min(stages, key=lambda stage: min(abs(stage.start - noon), abs(stage.end - noon)))
    return [best.cost_object]


def _equal(budget_ids: list[int]) -> dict[int, Fraction]:
    return {budget_id: Fraction(100, len(budget_ids)) for budget_id in budget_ids}


def _suggest(row: dict, stages: list[Stage], keys: dict[str, dict]) -> tuple[dict[int, Fraction], str]:
    if row["group"] == "tickets":
        return keys["tickets"], SOURCE_ROUTE
    if row["group"] == "lodging":
        nights = _invoice_nights(row)
        if nights:
            return _percents(night_weights(((midnight, Fraction(1)) for midnight in nights), stages)), SOURCE_NIGHTS
        return keys["time"], SOURCE_TIME
    stage_ids = list(dict.fromkeys(stage.cost_object for stage in stages))
    declared = row.get("budget_ids") or []
    chosen = [budget_id for budget_id in stage_ids if budget_id in declared]
    source = SOURCE_DECLARED
    if not chosen:
        chosen, source = _date_budgets(row, stages), SOURCE_DATE
    if len(chosen) == 1:
        return {chosen[0]: Fraction(100)}, source
    if row["group"] == "other":
        weights = {budget_id: keys["time"].get(budget_id, Fraction(0)) for budget_id in chosen}
        if sum(weights.values(), Fraction(0)) > 0:
            return _percents(weights), SOURCE_TIME
    return _equal(chosen), SOURCE_EQUAL


def allocation_stages(stages: list[dict]) -> list[Stage]:
    result = []
    for stage in stages:
        start, end = parse_moment(stage.get("start")), parse_moment(stage.get("end"))
        if start and end:
            result.append(Stage(start, end, stage.get("budget_id"), stage.get("city") or ""))
    return result


def _segment_days(segment: dict):
    start, end = parse_moment(segment.get("start")), parse_moment(segment.get("end"))
    if start is None or end is None:
        return
    for index, day in enumerate(segment.get("days") or []):
        day_start = start + DAY * index
        yield day_start, min(day_start + DAY, end), day


def _night_of(day_start: datetime) -> datetime:
    local = timezone.localtime(day_start)
    evening = timezone.make_aware(datetime.combine(local.date(), time(23)), timezone.get_current_timezone())
    if evening < day_start:
        evening += DAY
    return _local_midnight(timezone.localtime(evening).date() + DAY)


def _flat_keys(calculation_input: dict, stages: list[Stage], time_key: dict) -> tuple[dict, dict]:
    days, nights = [], []
    transfers = Fraction(0)
    for segment in calculation_input.get("segments") or []:
        foreign = segment.get("type") == "foreign"
        rate = Fraction(Decimal(str(segment.get("rate") or 0)))
        limit = Fraction(Decimal(str(segment.get("lodging_limit") or 0)))
        transfers += Fraction(int(segment.get("terminal_transfers") or 0), 2) * rate if foreign else 0
        for start, end, day in _segment_days(segment):
            if day.get("local_transport_eligible"):
                days.append((start, end, rate * (Fraction(1, 10) if foreign else Fraction(1, 5))))
            if day.get("lodging_eligible"):
                nights.append((_night_of(start), limit / 4 if foreign else rate * Fraction(3, 2)))
    local = day_weights(days, stages)
    if transfers:
        total_time = sum(time_key.values(), Fraction(0))
        for budget_id, value in time_key.items():
            local[budget_id] += transfers * value / total_time
    return local, night_weights(nights, stages)


def allocation_budget_ids(settlement: Settlement) -> list[int]:
    ids: list[int] = []
    for stage in (settlement.form_data or {}).get("stages") or []:
        if stage.get("budget_id") not in ids:
            ids.append(stage.get("budget_id"))
    for budget_id in settlement.extra_budget_ids or []:
        if budget_id not in ids:
            ids.append(budget_id)
    return ids


def apply_admin_budgets(settlement: Settlement, data, errors: dict) -> None:
    form = dict(settlement.form_data or {})
    stages = [dict(stage) for stage in form.get("stages") or []]
    current = set(allocation_budget_ids(settlement))

    def read_ids(field: str) -> list[int] | None:
        raw = data.get(field)
        if not isinstance(raw, list):
            errors[field] = "Niepoprawna lista budżetów."
            return None
        try:
            ids = [int(value) for value in raw]
        except (TypeError, ValueError):
            errors[field] = "Niepoprawna lista budżetów."
            return None
        known = Budget.objects.in_bulk(ids)
        for budget_id in ids:
            budget = known.get(budget_id)
            if budget is None or (not budget.is_active and budget_id not in current):
                errors[field] = "Wybierz budżet z listy."
                return None
        return ids

    if "stage_budget_ids" in data:
        ids = read_ids("stage_budget_ids")
        if ids is not None:
            if len(ids) != len(stages):
                errors["stage_budget_ids"] = "Podaj budżet dla każdego miejsca pobytu."
            else:
                renamed: dict[int, list[int]] = {}
                for stage, budget_id in zip(stages, ids):
                    renamed.setdefault(stage["budget_id"], [])
                    if budget_id not in renamed[stage["budget_id"]]:
                        renamed[stage["budget_id"]].append(budget_id)
                    stage["budget_id"] = budget_id
                for group in ("local_transport", "other"):
                    form[group] = [
                        {
                            **item,
                            "budget_ids": list(dict.fromkeys(
                                new for old in item["budget_ids"] for new in renamed.get(old, [old])
                            )),
                        } if item.get("budget_ids") else item
                        for item in form.get(group) or []
                    ]
                problem = cost_objects_error(ids)
                if problem:
                    errors["stage_budget_ids"] = problem
    extras = settlement.extra_budget_ids or []
    if "extra_budget_ids" in data:
        ids = read_ids("extra_budget_ids")
        if ids is not None:
            extras = list(dict.fromkeys(ids))
    if errors:
        return
    form["stages"] = stages
    settlement.form_data = form
    stage_ids = {stage["budget_id"] for stage in stages}
    settlement.extra_budget_ids = [budget_id for budget_id in extras if budget_id not in stage_ids]
    allowed = set(allocation_budget_ids(settlement))
    settlement.expense_assignments = {
        key: parts
        for key, parts in (settlement.expense_assignments or {}).items()
        if all(part["budget_id"] in allowed for part in parts)
    }


def read_assignments(data, settlement: Settlement, errors: dict) -> dict:
    raw = data.get("assignments")
    if not isinstance(raw, dict):
        errors["assignments"] = "Niepoprawne dane przypisań."
        return {}
    allowed = set(allocation_budget_ids(settlement))
    keys = {row["key"] for row in expense_rows(settlement.request, settlement.form_data, settlement.fx_snapshot)}
    keys |= {f"{RULE_PREFIX}{category}" for category in CATEGORIES}
    result = {}
    for key, parts in raw.items():
        if key not in keys:
            continue
        if not isinstance(parts, list) or not parts:
            errors[key] = "Wskaż budżet dla wydatku."
            continue
        cleaned = []
        total = Decimal("0")
        for part in parts:
            try:
                budget_id = int(part.get("budget_id"))
                percent = Decimal(str(part.get("percent")).replace(",", "."))
            except (AttributeError, TypeError, ValueError, InvalidOperation):
                errors[key] = "Niepoprawny podział wydatku."
                break
            if budget_id not in allowed:
                errors[key] = "Wydatek można przypisać tylko do budżetów tej delegacji."
                break
            if not percent.is_finite() or percent < 0 or percent > 100:
                errors[key] = "Udział musi być liczbą od 0 do 100."
                break
            if percent > 0:
                cleaned.append({"budget_id": budget_id, "percent": str(percent.normalize())})
                total += percent
        else:
            if len({part["budget_id"] for part in cleaned}) != len(cleaned):
                errors[key] = "Każdy budżet może wystąpić przy wydatku tylko raz."
            elif total != 100:
                errors[key] = "Udziały budżetów muszą dać razem 100%."
            else:
                result[key] = cleaned
    return result


def compute_allocation(req: TravelRequest, settlement: Settlement) -> dict | None:
    form = settlement.form_data or {}
    totals = (settlement.result or {}).get("totals_pln")
    trip_start, trip_end = parse_moment(form.get("start")), parse_moment(form.get("end"))
    stages = allocation_stages(form.get("stages") or [])
    if not totals or not stages or trip_start is None or trip_end is None:
        return None
    extra_ids = [budget_id for budget_id in settlement.extra_budget_ids or []]
    budgets = Budget.objects.in_bulk({stage.cost_object for stage in stages} | set(extra_ids))
    stages = [stage for stage in stages if stage.cost_object in budgets]
    if not stages:
        return None

    stage_ids = list(dict.fromkeys(stage.cost_object for stage in stages))
    order = stage_ids + [budget_id for budget_id in dict.fromkeys(extra_ids) if budget_id in budgets and budget_id not in stage_ids]
    calculation_input = settlement.calculation_input or {}
    rows = expense_rows(req, form, settlement.fx_snapshot)

    time_key = time_weights(trip_start, trip_end, stages)
    time_percent = _percents(time_key)
    home = (req.departure_city, req.return_city)
    ticket_rows = [row for row in rows if row["group"] == "tickets"]
    ticket_key = route_weights(
        [Fraction(item_amount(row, calculation_input)) for row in ticket_rows],
        [(item.get("from") or "", item.get("to") or "") for item in form.get("tickets") or []],
        stages, *home,
    )
    km_key = route_weights(
        [Fraction(Decimal(str(leg.get("km") or 0))) for leg in form.get("distance_legs") or []],
        [(leg.get("from") or "", leg.get("to") or "") for leg in form.get("distance_legs") or []],
        stages, *home,
    )
    local_key, nights_key = _flat_keys(calculation_input, stages, time_key)

    def usable(key: dict | None) -> bool:
        return bool(key) and sum(key.values(), Fraction(0)) > 0

    keys = {"time": time_percent, "tickets": _percents(ticket_key) if usable(ticket_key) else time_percent}
    rule_keys = {
        "D": (time_key, SOURCE_TIME, "według czasu podróży"),
        "P": (km_key or {}, SOURCE_ROUTE, "według odcinków dojazdu i powrotu"),
        "K": (local_key, SOURCE_DAYS, "za każdą dobę, po równo między budżety doby"),
        "N": (nights_key, SOURCE_NIGHTS, "za każdą noc, do budżetu etapu następnego dnia"),
        "W": (time_key, SOURCE_TIME, "według czasu podróży"),
    }

    amounts = {budget_id: {category: ZERO for category in CATEGORIES} for budget_id in order}
    assignments = settlement.expense_assignments or {}
    itemized = {category: ZERO for category in CATEGORIES}
    items = []

    def manual_percents(key: str) -> dict[int, Fraction] | None:
        manual = assignments.get(key)
        if manual and all(part["budget_id"] in amounts for part in manual):
            return {part["budget_id"]: Fraction(Decimal(part["percent"])) for part in manual}
        return None

    def split(category: str, amount: Decimal, percents: dict[int, Fraction]) -> list[tuple[int, Decimal]]:
        if amount <= 0:
            return []
        shares = {budget_id: percents[budget_id] for budget_id in order if percents.get(budget_id)}
        parts = split_by_weights(amount, shares)
        for budget_id, part in parts.items():
            amounts[budget_id][category] += part
        return list(parts.items())

    for row in rows:
        category = GROUP_CATEGORY[row["group"]]
        amount = min(item_amount(row, calculation_input), _money(totals[category]) - itemized[category])
        amount = max(amount, ZERO)
        itemized[category] += amount
        suggested, suggested_source = _suggest(row, stages, keys)
        manual = manual_percents(row["key"])
        percents, source = (manual, SOURCE_MANUAL) if manual else (suggested, suggested_source)
        parts = split(category, amount, percents)
        items.append(
            {
                "key": row["key"],
                "group": row["group"],
                "label": row["label"],
                "description": row["description"],
                "expense_date": row["expense_date"],
                "amount_pln": str(amount),
                "source": source,
                "parts": [
                    {"budget_id": budget_id, "percent": _percent_text(percents[budget_id]), "amount": str(part)}
                    for budget_id, part in parts
                ],
            }
        )

    for category in CATEGORIES:
        rest = _money(totals[category]) - itemized[category]
        key = f"{RULE_PREFIX}{category}"
        weights, rule_source, description = rule_keys[category]
        if not usable(weights):
            weights, rule_source, description = time_key, SOURCE_TIME, "według czasu podróży"
        manual = manual_percents(key)
        percents, source = (manual, SOURCE_MANUAL) if manual else (_percents(weights), rule_source)
        parts = split(category, rest, percents)
        if rest > 0:
            items.append(
                {
                    "key": key,
                    "group": "rule",
                    "label": RULE_LABELS[category],
                    "description": f"należność liczona bez rachunków - {description}",
                    "expense_date": None,
                    "amount_pln": str(rest),
                    "source": source,
                    "parts": [
                        {"budget_id": budget_id, "percent": _percent_text(percents[budget_id]), "amount": str(part)}
                        for budget_id, part in parts
                    ],
                }
            )

    return {
        "budgets": [
            {
                "budget": serialize_budget(budgets[budget_id]),
                "extra": budget_id not in stage_ids,
                "amounts": {
                    **{category: str(amounts[budget_id][category]) for category in CATEGORIES},
                    "C": str(sum(amounts[budget_id].values(), ZERO)),
                },
            }
            for budget_id in order
        ],
        "items": items,
        "totals": {**{category: totals[category] for category in CATEGORIES}, "C": totals["C"]},
    }
