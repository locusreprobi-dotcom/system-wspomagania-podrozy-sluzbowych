from __future__ import annotations

from decimal import Decimal

from config.allocation import cost_objects_error
from integrations.models import CountryAllowance

from .budgets import serialize_budget
from .models import Budget, TravelRequest, TripStage
from .parsing import parse_moment, read_decimal

CENT = Decimal("0.01")
MAX_STAGES = 20
STAGE_LODGING_MODES = (
    TravelRequest.LODGING_INVOICE, TravelRequest.LODGING_FLAT, TravelRequest.LODGING_PROVIDED,
)


def _decimal_text(value) -> str | None:
    return None if value is None else str(Decimal(str(value)).quantize(CENT))


def stage_country(stage: dict) -> dict | None:
    if not stage.get("country_name"):
        return None
    return {
        "country_name": stage["country_name"],
        "currency": stage.get("currency") or "PLN",
        "daily_allowance": stage.get("daily_allowance") or "0",
        "lodging_limit": stage.get("lodging_limit") or "0",
    }


def _stage_meals(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    return {key: bool(raw.get(key)) for key in ("breakfast", "lunch", "dinner")}


def request_stages(req: TravelRequest) -> list[dict]:
    if not req.pk or hasattr(req, "_stages"):
        return list(getattr(req, "_stages", []))
    return [
        {
            "city": stage.city,
            "start": stage.start.isoformat(),
            "end": stage.end.isoformat(),
            "budget_id": stage.budget_id,
            "country_name": stage.country_name,
            "currency": stage.currency,
            "daily_allowance": _decimal_text(stage.daily_allowance),
            "lodging_limit": _decimal_text(stage.lodging_limit),
            "border_in": stage.border_in.isoformat() if stage.border_in else None,
            "lodging": stage.lodging,
            "lodging_mode": stage.lodging_mode,
            "planned_lodging_cost": _decimal_text(stage.planned_lodging_cost),
            "meals": {
                "breakfast": stage.meals_breakfast,
                "lunch": stage.meals_lunch,
                "dinner": stage.meals_dinner,
            },
        }
        for stage in req.stages.all()
    ]


def _country_snapshot(name: str, known: dict[str, dict]) -> dict | None:
    if name in known:
        return known[name]
    country = CountryAllowance.objects.filter(country_name=name, is_active=True).first()
    if country is None:
        return None
    return {
        "country_name": country.country_name,
        "currency": country.currency,
        "daily_allowance": _decimal_text(country.daily_allowance),
        "lodging_limit": _decimal_text(country.lodging_limit),
    }


def read_stages(
    data, trip_start, trip_end, default_city: str, errors: dict, *,
    field: str = "stages", allowed_inactive: set[int] | frozenset = frozenset(),
    foreign: bool = False, known_countries: dict[str, dict] | None = None,
    require_budget: bool = True,
) -> list[dict]:
    known_countries = known_countries or {}
    raw = data.get(field)
    if isinstance(raw, list) and not raw and not require_budget:
        return []
    if not isinstance(raw, list) or not raw:
        errors[field] = "Wybierz budżet, z którego finansowana jest delegacja."
        return []
    if len(raw) > MAX_STAGES:
        errors[field] = "Zbyt wiele etapów podróży."
        return []
    single = len(raw) == 1
    stages = []
    previous_end = None
    previous_country = ""
    last_crossing = None
    for index, entry in enumerate(raw):
        label = f"{field}[{index}]"
        number = f"Etap {index + 1}: " if not single else ""
        if not isinstance(entry, dict):
            errors[label] = f"{number}niepoprawne dane."
            continue
        budget = None
        try:
            budget = Budget.objects.filter(pk=int(entry.get("budget_id"))).first()
        except (TypeError, ValueError):
            pass
        if budget is None or (not budget.is_active and budget.pk not in allowed_inactive):
            if require_budget:
                errors[label] = f"{number}wybierz budżet z listy."
                continue
            budget = None
        city = str(entry.get("city") or "").strip()[:120] or (default_city if single else "")
        if not city and not require_budget:
            city = "-"
        if not city:
            errors[label] = f"{number}podaj miejscowość."
            continue
        if single:
            start, end = trip_start, trip_end
        else:
            start, end = parse_moment(entry.get("start")), parse_moment(entry.get("end"))
            if start is None or end is None:
                errors[label] = f"{number}podaj termin pobytu."
                continue
            if end <= start:
                errors[label] = f"{number}koniec pobytu musi być późniejszy niż początek."
                continue
            if trip_start is not None and trip_end is not None and (start < trip_start or end > trip_end):
                errors[label] = f"{number}termin musi mieścić się w terminie podróży."
                continue
            if previous_end is not None and start < previous_end:
                errors[label] = f"{number}etapy muszą następować po sobie i nie mogą na siebie nachodzić."
                continue
        if start is None or end is None:
            continue

        country = None
        border_in = None
        name = str(entry.get("country_name") or "").strip() if foreign else ""
        if name:
            country = _country_snapshot(name, known_countries)
            if country is None:
                errors[label] = f"{number}wybierz kraj z listy stawek."
                continue
        if foreign and name != previous_country:
            border_in = parse_moment(entry.get("border_in"))
            lower = previous_end or start
            where = f"do kraju {name}" if name else "do Polski"
            if border_in is None:
                errors[label] = f"{number}podaj chwilę przekroczenia granicy przy wjeździe {where}."
                continue
            if border_in < lower or border_in > end or (last_crossing and border_in <= last_crossing):
                errors[label] = (
                    f"{number}przekroczenie granicy musi przypadać po "
                    f"{'zakończeniu poprzedniego etapu' if previous_end else 'wyjeździe'} i przed końcem etapu."
                )
                continue
            last_crossing = border_in
        previous_country = name
        previous_end = end

        lodging = bool(entry.get("lodging"))
        lodging_mode = entry.get("lodging_mode") if lodging else ""
        if lodging_mode not in STAGE_LODGING_MODES:
            lodging_mode = None if lodging else ""
        cost_errors: dict = {}
        cost = (
            read_decimal(entry, "planned_lodging_cost", cost_errors)
            if lodging and lodging_mode in (None, TravelRequest.LODGING_INVOICE) else Decimal("0")
        )
        if cost_errors:
            errors[label] = f"{number}szacowany koszt noclegu: {next(iter(cost_errors.values()))}"
            continue
        stages.append(
            {
                "city": city,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "budget_id": budget.pk if budget else None,
                "country_name": country["country_name"] if country else "",
                "currency": country["currency"] if country else "",
                "daily_allowance": country["daily_allowance"] if country else None,
                "lodging_limit": country["lodging_limit"] if country else None,
                "border_in": border_in.isoformat() if border_in else None,
                "lodging": lodging,
                "lodging_mode": lodging_mode,
                "planned_lodging_cost": _decimal_text(cost),
                "meals": _stage_meals(entry.get("meals")),
            }
        )
    problem = cost_objects_error([stage["budget_id"] for stage in stages if stage["budget_id"] is not None])
    if problem and field not in errors:
        errors[field] = problem
    return stages


def save_stages(req: TravelRequest) -> None:
    stages = getattr(req, "_stages", None)
    if stages is None:
        return
    req.stages.all().delete()
    TripStage.objects.bulk_create(
        [
            TripStage(
                request=req,
                order=order,
                city=stage["city"],
                start=parse_moment(stage["start"]),
                end=parse_moment(stage["end"]),
                budget_id=stage["budget_id"],
                country_name=stage.get("country_name") or "",
                currency=stage.get("currency") or "",
                daily_allowance=stage.get("daily_allowance"),
                lodging_limit=stage.get("lodging_limit"),
                border_in=parse_moment(stage.get("border_in")),
                lodging=bool(stage.get("lodging")),
                lodging_mode=stage.get("lodging_mode") or "",
                planned_lodging_cost=stage.get("planned_lodging_cost") or Decimal("0"),
                meals_breakfast=bool((stage.get("meals") or {}).get("breakfast")),
                meals_lunch=bool((stage.get("meals") or {}).get("lunch")),
                meals_dinner=bool((stage.get("meals") or {}).get("dinner")),
            )
            for order, stage in enumerate(stages)
        ]
    )


def serialize_stages(stages: list[dict]) -> list[dict]:
    budgets = Budget.objects.in_bulk({stage["budget_id"] for stage in stages})
    return [
        {**stage, "budget": serialize_budget(budgets[stage["budget_id"]])}
        for stage in stages
        if stage["budget_id"] in budgets
    ]
