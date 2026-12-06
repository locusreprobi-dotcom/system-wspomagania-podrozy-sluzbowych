from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from config.allocation import outbound_and_return
from config.calculations import calculate_settlement
from integrations.nbp import NBPConnectionError, NBPError
from integrations.payload import prepare_calculation_input

from .models import Settlement, SystemSettings, TravelRequest
from .parsing import parse_moment, read_choice, read_datetime, read_decimal, read_text
from .stages import read_stages, request_stages, stage_country

ZERO = Decimal("0")
CENT = Decimal("0.01")
MAX_TRIP_DAYS = 366
MAX_EXPENSE_ITEMS = 100
MEAL_KEYS = ("breakfast", "lunch", "dinner")
NO_MEALS = {key: False for key in MEAL_KEYS}
NIGHT_NEEDS_LODGING_MESSAGE = "Podróż obejmuje noc - wybierz, jak rozliczany jest nocleg."
NO_NIGHT_MESSAGE = "Podróż nie obejmuje żadnej nocy, więc nocleg nie przysługuje."
PLACE_DOMESTIC = "domestic"
PLACE_FOREIGN = "foreign"
PART_TRIP = "trip"
PART_OUTBOUND = "outbound"
PART_ABROAD = "abroad"
PART_RETURN = "return"
PART_LABELS = {
    PART_TRIP: "",
    PART_OUTBOUND: "Dojazd w Polsce",
    PART_ABROAD: "Pobyt za granicą",
    PART_RETURN: "Powrót w Polsce",
}
VEHICLE_KEYS = {
    TravelRequest.VEHICLE_CAR_SMALL: "car_up_to_900",
    TravelRequest.VEHICLE_CAR_LARGE: "car_over_900",
    TravelRequest.VEHICLE_MOTORCYCLE: "motorcycle",
    TravelRequest.VEHICLE_MOPED: "moped",
}


class RatesUnavailable(APIException):
    status_code = 503
    default_detail = "NBP jest chwilowo niedostępny. Spróbuj ponownie za chwilę."
    default_code = "nbp_unavailable"


def evaluate_input(input_data: dict) -> tuple[dict, list[dict], dict]:
    calculation_input, fx_snapshot = prepare_calculation_input(input_data)
    try:
        result = calculate_settlement(calculation_input)
    except (KeyError, TypeError) as exc:
        raise ValueError(str(exc)) from exc
    return calculation_input, fx_snapshot, result


def _validate_period(start, end, errors: dict, start_field: str, end_field: str) -> None:
    if start is None or end is None:
        return
    if end <= start:
        errors[end_field] = "Zakończenie musi być późniejsze niż rozpoczęcie."
    elif (end - start).days >= MAX_TRIP_DAYS:
        errors[end_field] = "Podróż nie może trwać dłużej niż rok."


def day_count(start: datetime, end: datetime) -> int:
    seconds = (end - start).total_seconds()
    return max(0, math.ceil(seconds / 86400))


def night_count(start: datetime, end: datetime) -> int:
    nights = (timezone.localtime(end).date() - timezone.localtime(start).date()).days
    return max(0, min(nights, day_count(start, end)))


def _crossings(stages, border_back) -> list[tuple]:
    crossings = []
    last = None
    for stage in stages or []:
        country = stage_country(stage)
        if (country or {}).get("country_name") != (last or {}).get("country_name"):
            moment = parse_moment(stage.get("border_in"))
            if moment is not None:
                crossings.append((moment, country))
        last = country
    if last is not None and border_back is not None:
        crossings.append((border_back, None))
    return crossings


def trip_parts(req: TravelRequest, start, end, stages=None, border_back=None) -> list[dict]:
    if not req.is_foreign:
        return [_part(PART_TRIP, "", None, start, end)]
    bounds = []
    country, moment = None, start
    for crossing, next_country in _crossings(stages, border_back):
        bounds.append((country, moment, crossing))
        country, moment = next_country, crossing
    bounds.append((country, moment, end))
    foreign_count = sum(1 for country, _, _ in bounds if country)
    parts = []
    abroad_index = 0
    for index, (country, part_start, part_end) in enumerate(bounds):
        if country:
            abroad_index += 1
            key = PART_ABROAD if abroad_index == 1 else f"{PART_ABROAD}-{abroad_index}"
            name = country["country_name"]
            label = (
                f"Pobyt: {name}" if foreign_count > 1 and name
                else f"{PART_LABELS[PART_ABROAD]} - {name}" if name
                else PART_LABELS[PART_ABROAD]
            )
            parts.append(_part(key, label, country, part_start, part_end))
        elif part_end > part_start:
            key = (
                PART_OUTBOUND if index == 0
                else PART_RETURN if index == len(bounds) - 1
                else f"domestic-{index}"
            )
            parts.append(_part(key, PART_LABELS.get(key, "Przejazd w Polsce"), None, part_start, part_end))
    return parts


def _part(key: str, label: str, country, start, end) -> dict:
    return {
        "key": key,
        "label": label,
        "foreign": country is not None,
        "country": country,
        "start": start,
        "end": end,
        "days": day_count(start, end),
    }


def form_parts(req: TravelRequest, form: dict) -> list[dict]:
    return trip_parts(
        req,
        parse_moment(form.get("start")),
        parse_moment(form.get("end")),
        form.get("stages"),
        parse_moment(form.get("border_back")),
    )


def _is_stay(part: dict) -> bool:
    return part["key"] == PART_TRIP or part["foreign"]


def stay_days(parts: list[dict]) -> int:
    return sum(part["days"] for part in parts if _is_stay(part))


def default_days(req: TravelRequest, parts: list[dict], stages=None) -> list[dict]:
    stays = []
    for stage in stages or []:
        begin, finish = parse_moment(stage.get("start")), parse_moment(stage.get("end"))
        if begin and finish and isinstance(stage.get("meals"), dict):
            stays.append((begin, finish, stage["meals"]))

    def meals_at(moment) -> dict:
        if not stays:
            return planned_meals(req)
        distance = lambda stay: (  # noqa: E731
            0 if stay[0] <= moment <= stay[1] else min(abs(moment - stay[0]), abs(moment - stay[1])).total_seconds()
        )
        chosen = min(stays, key=distance)[2]
        return {key: bool(chosen.get(key)) for key in MEAL_KEYS}

    days = []
    for part in parts:
        for index in range(part["days"]):
            if not _is_stay(part):
                days.append(dict(NO_MEALS))
                continue
            day_start = part["start"] + timedelta(days=index)
            middle = min(day_start + timedelta(hours=12), part["end"])
            days.append(meals_at(middle))
    return days


def settlement_modes(req: TravelRequest, form: dict | None) -> dict:
    form = form or {}
    transport = form.get("transport_mode") or req.transport_mode
    vehicle = ""
    km_rate = ZERO
    if transport == TravelRequest.TRANSPORT_PRIVATE_CAR:
        vehicle = form.get("vehicle_type") or req.vehicle_type or TravelRequest.VEHICLE_CAR_LARGE
        if form.get("km_rate") not in (None, ""):
            km_rate = Decimal(str(form["km_rate"]))
        elif vehicle == req.vehicle_type and req.km_rate:
            km_rate = req.km_rate
        else:
            km_rate = SystemSettings.load().km_rate_for(vehicle)
    lodging = form.get("lodging_mode") or req.lodging_mode
    local = form.get("local_transport_mode") or req.local_transport_mode
    return {
        "transport_mode": transport,
        "transport_mode_label": dict(TravelRequest.TRANSPORT_CHOICES)[transport],
        "uses_vehicle": transport in (
            TravelRequest.TRANSPORT_COMPANY_CAR, TravelRequest.TRANSPORT_PRIVATE_CAR
        ),
        "vehicle_type": vehicle,
        "vehicle_type_label": dict(TravelRequest.VEHICLE_CHOICES).get(vehicle, ""),
        "km_rate": km_rate,
        "lodging_mode": lodging,
        "lodging_mode_label": dict(TravelRequest.LODGING_CHOICES)[lodging],
        "local_transport_mode": local,
        "local_transport_mode_label": dict(TravelRequest.LOCAL_CHOICES)[local],
    }


def lodging_mode_of(stages: list[dict]) -> str:
    modes = {stage.get("lodging_mode") for stage in stages if stage.get("lodging")}
    if not modes:
        return TravelRequest.LODGING_NONE
    for mode in (TravelRequest.LODGING_INVOICE, TravelRequest.LODGING_FLAT, TravelRequest.LODGING_PROVIDED):
        if mode in modes:
            return mode
    return TravelRequest.LODGING_NONE


def planned_meals(req: TravelRequest) -> dict:
    return {
        "breakfast": req.meals_breakfast,
        "lunch": req.meals_lunch,
        "dinner": req.meals_dinner,
    }


def apply_request_data(req: TravelRequest, data, *, for_estimate: bool = False) -> None:
    errors: dict = {}

    req.purpose = read_text(data, "purpose", errors, required=True, max_length=2000)
    req.departure_city = read_text(data, "departure_city", errors, required=True, max_length=120)
    req.return_city = read_text(data, "return_city", errors, max_length=120) or req.departure_city
    req.destination_city = read_text(data, "destination_city", errors, required=True, max_length=120)
    req.notes = read_text(data, "notes", errors, max_length=2000)

    req.trip_type = read_choice(
        data, "trip_type", TravelRequest.TRIP_CHOICES, errors, default=TravelRequest.TRIP_DOMESTIC
    )
    system = SystemSettings.load()
    is_foreign = req.trip_type == TravelRequest.TRIP_FOREIGN

    start = read_datetime(data, "planned_start", errors)
    end = read_datetime(data, "planned_end", errors)
    _validate_period(start, end, errors, "planned_start", "planned_end")
    if start is not None:
        req.planned_start = start
    if end is not None:
        req.planned_end = end

    already_used = set(req.stages.values_list("budget_id", flat=True)) if req.pk else frozenset()
    stage_errors: dict = {}
    stages = read_stages(
        data, start, end, req.destination_city, stage_errors,
        allowed_inactive=already_used, foreign=is_foreign, require_budget=not for_estimate,
    )
    errors.update(stage_errors)
    req._stages = stages
    if len(stages) > 1:
        req.destination_city = ", ".join(stage["city"] for stage in stages)[:120]

    foreign_stages = [stage for stage in stages if stage.get("country_name")]
    if is_foreign:
        if foreign_stages:
            first = foreign_stages[0]
            req.country_name = first["country_name"]
            req.currency = first["currency"]
            req.daily_allowance = Decimal(first["daily_allowance"])
            req.lodging_limit = Decimal(first["lodging_limit"])
        elif not stage_errors:
            errors["stages"] = (
                "Wybierz inny kraj docelowy niż Polska. Jeśli podróż odbywa się tylko na terenie kraju, "
                "zmień rodzaj podróży na „Krajowa”."
            )
        if not foreign_stages:
            req.country_name, req.currency, req.lodging_limit = "", "PLN", None
            req.daily_allowance = system.domestic_diet_rate
        req.domestic_allowance = system.domestic_diet_rate
        crossings = [parse_moment(stage["border_in"]) for stage in stages if stage.get("border_in")]
        req.planned_border_out = crossings[0] if crossings else None
        req.planned_border_back = None
        if stages and stages[-1].get("country_name"):
            border_back = read_datetime(data, "planned_border_back", errors)
            if border_back is not None and end is not None:
                if (crossings and border_back <= crossings[-1]) or border_back > end:
                    errors["planned_border_back"] = (
                        "Powrót do Polski musi przypadać po wjeździe do ostatniego kraju i nie później niż powrót."
                    )
            req.planned_border_back = border_back
    else:
        req.country_name = ""
        req.currency = "PLN"
        req.daily_allowance = system.domestic_diet_rate
        req.lodging_limit = None
        req.domestic_allowance = None
        req.planned_border_out = req.planned_border_back = None

    req.transport_mode = read_choice(
        data, "transport_mode", TravelRequest.TRANSPORT_CHOICES, errors,
        default=TravelRequest.TRANSPORT_PUBLIC,
    )
    if req.transport_mode == TravelRequest.TRANSPORT_PRIVATE_CAR:
        req.vehicle_type = read_choice(
            data, "vehicle_type", TravelRequest.VEHICLE_CHOICES, errors,
            default=TravelRequest.VEHICLE_CAR_LARGE,
        )
        req.vehicle_registration = _registration(data, errors)
        req.planned_distance_legs = distance_legs(data, "planned_distance_legs", errors)
        req.planned_distance_km = (
            sum((Decimal(leg["km"]) for leg in req.planned_distance_legs), ZERO)
            if req.planned_distance_legs else read_decimal(data, "planned_distance_km", errors)
        )
        if req.planned_distance_km <= 0 and "planned_distance_km" not in errors:
            errors["planned_distance_km"] = "Podaj planowany przebieg w kilometrach."
        req.km_rate = system.km_rate_for(req.vehicle_type)
    else:
        req.vehicle_type = ""
        req.vehicle_registration = ""
        req.planned_distance_km = ZERO
        req.planned_distance_legs = []
        req.km_rate = ZERO

    with_lodging = [stage for stage in stages if stage.get("lodging")]
    for index, stage in enumerate(stages):
        if stage.get("lodging") and not stage.get("lodging_mode"):
            errors.setdefault(
                f"stages[{index}]",
                (f"Etap {index + 1}: " if len(stages) > 1 else "") + "wybierz, jak rozliczany jest nocleg.",
            )
        if stage.get("lodging_mode") != TravelRequest.LODGING_INVOICE:
            stage["planned_lodging_cost"] = "0.00"
    req.lodging_mode = lodging_mode_of(stages) if stages else TravelRequest.LODGING_NONE
    for index, stage in enumerate(stages):
        if stage.get("lodging") and night_count(
            parse_moment(stage["start"]), parse_moment(stage["end"])
        ) == 0:
            errors.setdefault(
                f"stages[{index}]",
                (f"Etap {index + 1}: " if len(stages) > 1 else "")
                + "pobyt nie obejmuje żadnej nocy, więc nocleg nie przysługuje.",
            )
    if stages and not with_lodging:
        req.lodging_mode = TravelRequest.LODGING_NONE
    if start is not None and end is not None and end > start:
        nights = night_count(start, end)
        if nights == 0 and req.lodging_mode != TravelRequest.LODGING_NONE:
            errors["lodging_mode"] = NO_NIGHT_MESSAGE
        elif nights > 0 and req.lodging_mode == TravelRequest.LODGING_NONE and stages and not with_lodging:
            errors["lodging"] = (
                "Podróż obejmuje noc - zaznacz nocleg przy etapie, w którym nocujesz."
            )
    req.local_transport_mode = read_choice(
        data, "local_transport_mode", TravelRequest.LOCAL_CHOICES, errors,
        default=TravelRequest.LOCAL_NONE,
    )
    if req.is_foreign and req.uses_vehicle and req.local_transport_mode == TravelRequest.LOCAL_FLAT:
        errors["local_transport_mode"] = (
            "Ryczałt na dojazdy nie przysługuje przy podróży zagranicznej pojazdem."
        )

    meals = data.get("meals") if isinstance(data.get("meals"), dict) else {}
    req.meals_breakfast = bool(meals.get("breakfast"))
    req.meals_lunch = bool(meals.get("lunch"))
    req.meals_dinner = bool(meals.get("dinner"))
    for stage in stages:
        if not isinstance(stage.get("meals"), dict):
            stage["meals"] = planned_meals(req)
    stage_meals = [stage["meals"] for stage in stages if isinstance(stage.get("meals"), dict)]
    if stage_meals:
        req.meals_breakfast = any(item["breakfast"] for item in stage_meals)
        req.meals_lunch = any(item["lunch"] for item in stage_meals)
        req.meals_dinner = any(item["dinner"] for item in stage_meals)

    req.advance_amount = read_decimal(data, "advance_amount", errors)
    req.planned_transport_cost = (
        read_decimal(data, "planned_transport_cost", errors)
        if req.transport_mode != TravelRequest.TRANSPORT_PRIVATE_CAR else ZERO
    )
    req.planned_lodging_cost = (
        sum((Decimal(stage["planned_lodging_cost"] or "0") for stage in stages), ZERO)
        if req.lodging_mode == TravelRequest.LODGING_INVOICE else ZERO
    )
    raw_items = data.get("planned_other_items")
    req.planned_other_items = _planned_items(raw_items if isinstance(raw_items, list) else [], errors)
    req.planned_other_cost = sum((Decimal(item["amount"]) for item in req.planned_other_items), ZERO)

    if errors:
        raise ValidationError(errors)


def _registration(data, errors: dict) -> str:
    value = " ".join(str(data.get("vehicle_registration") or "").upper().split())
    if len(value) > 15:
        errors["vehicle_registration"] = "Maksymalnie 15 znaków."
        return ""
    return value


def distance_legs(data, field: str, errors: dict, period: tuple[date, date] | None = None) -> list[dict]:
    raw = data.get(field)
    if not isinstance(raw, list):
        return []
    if len(raw) > MAX_EXPENSE_ITEMS:
        errors[field] = "Zbyt wiele odcinków."
        return []
    legs = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            continue
        leg_errors: dict = {}
        km = read_decimal(entry, "km", leg_errors)
        if leg_errors:
            errors[f"{field}[{index}]"] = f"Odcinek {index + 1}: {next(iter(leg_errors.values()))}"
            continue
        leg = {
            "from": str(entry.get("from") or "").strip()[:120],
            "to": str(entry.get("to") or "").strip()[:120],
            "km": str(km),
        }
        if entry.get("date"):
            try:
                leg_date = date.fromisoformat(str(entry["date"]))
            except ValueError:
                errors[f"{field}[{index}]"] = f"Odcinek {index + 1}: niepoprawna data przejazdu."
                continue
            if period and not period[0] <= leg_date <= period[1]:
                errors[f"{field}[{index}]"] = (
                    f"Odcinek {index + 1}: data przejazdu musi przypadać w terminie podróży ({_period_text(period)})."
                )
                continue
            leg["date"] = leg_date.isoformat()
        legs.append(leg)
    return legs


def _planned_items(raw: list, errors: dict) -> list[dict]:
    if len(raw) > MAX_EXPENSE_ITEMS:
        errors["planned_other_items"] = "Zbyt wiele pozycji."
        return []
    items = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            continue
        description = str(entry.get("description") or "").strip()[:200]
        item_errors: dict = {}
        amount = read_decimal(entry, "amount", item_errors)
        if not description and amount <= 0 and not item_errors:
            continue
        if not description:
            errors[f"planned_other_items[{index}]"] = f"Pozycja {index + 1}: podaj, na co jest wydatek."
        elif item_errors or amount <= 0:
            errors[f"planned_other_items[{index}]"] = f"Pozycja {index + 1}: podaj szacowaną kwotę."
        else:
            items.append({"description": description, "amount": str(amount)})
    return items


def _money(value) -> str:
    return str(Decimal(str(value)).quantize(CENT))


def estimate_request(req: TravelRequest) -> dict:
    form = default_settlement_form(req)
    form["distance_km"] = str(req.planned_distance_km)
    planned = req.planned_transport_cost + req.planned_lodging_cost + req.planned_other_cost
    estimate = {
        "days": len(form["days"]),
        "nights": night_count(req.planned_start, req.planned_end),
        "diet": None,
        "diet_domestic": None,
        "diet_foreign": None,
        "mileage": None,
        "local_transport_flat": None,
        "lodging_flat": None,
        "planned_transport_cost": _money(req.planned_transport_cost),
        "planned_lodging_cost": _money(req.planned_lodging_cost),
        "planned_other_cost": _money(req.planned_other_cost),
        "total": None,
        "advance": _money(req.advance_amount),
        "warning": None,
    }
    try:
        _, _, result = evaluate_input(
            build_input_data(
                req, req.planned_start, req.planned_end, form, assume_consents=True
            )
        )
    except NBPError:
        estimate["warning"] = (
            "Nie udało się pobrać kursu NBP - szacunek nie obejmuje diet i ryczałtów."
        )
        estimate["total"] = _money(planned)
        return estimate
    except ValueError as exc:
        raise ValidationError({"detail": str(exc)}) from exc

    totals = result["totals_pln"]
    estimate.update(
        diet=totals["D"],
        diet_domestic=totals["D_kr"],
        diet_foreign=totals["D_zag"],
        mileage=totals["P"],
        local_transport_flat=totals["K"],
        lodging_flat=totals["N"],
        total=_money(Decimal(totals["C"]) + planned),
    )
    return estimate


def default_settlement_form(req: TravelRequest) -> dict:
    stages = request_stages(req)
    parts = trip_parts(req, req.planned_start, req.planned_end, stages, req.planned_border_back)
    return {
        "start": req.planned_start.isoformat(),
        "end": req.planned_end.isoformat(),
        "border_out": req.planned_border_out.isoformat() if req.planned_border_out else None,
        "border_back": req.planned_border_back.isoformat() if req.planned_border_back else None,
        "days": default_days(req, parts, stages),
        "stages": stages,
        "transport_mode": req.transport_mode,
        "vehicle_type": req.vehicle_type,
        "vehicle_registration": req.vehicle_registration,
        "km_rate": str(req.km_rate),
        "lodging_mode": req.lodging_mode,
        "local_transport_mode": req.local_transport_mode,
        "local_transport_days": [True] * stay_days(parts),
        "tickets": [],
        "distance_km": str(req.planned_distance_km),
        "distance_legs": list(req.planned_distance_legs or []),
        "local_transport": [],
        "lodging": [],
        "lodging_flat_days": default_flat_lodging_days(req, parts, stages),
        "lodging_flat_nights": sum(default_flat_lodging_days(req, parts, stages)),
        "other": [],
        "terminal_transfers": 0,
        "notes": "",
    }


def _period_text(period: tuple[date, date]) -> str:
    return f"{period[0]:%d.%m.%Y} - {period[1]:%d.%m.%Y}"


def _expense_items(
    data, field: str, errors: dict, *, with_nights: bool = False, with_place: bool = False,
    stage_count: int = 0, stage_budgets: list[int] | None = None, with_route: bool = False,
    period: tuple[date, date] | None = None,
) -> list[dict]:
    stage_budgets = stage_budgets or []
    raw = data.get(field) or []
    if not isinstance(raw, list) or len(raw) > MAX_EXPENSE_ITEMS:
        errors[field] = "Niepoprawna lista wydatków."
        return []
    items = []
    today = timezone.localdate()
    for index, entry in enumerate(raw):
        label = f"{field}[{index}]"
        if not isinstance(entry, dict):
            errors[label] = "Niepoprawna pozycja."
            continue
        item_errors: dict = {}
        amount = read_decimal(entry, "amount", item_errors)
        if "amount" not in item_errors and amount <= 0:
            item_errors["amount"] = "Podaj kwotę większą od zera."
        currency = str(entry.get("currency") or "PLN").strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            item_errors["currency"] = "Niepoprawny kod waluty."
        try:
            spent_on = date.fromisoformat(str(entry.get("expense_date") or ""))
        except ValueError:
            spent_on = None
            item_errors["expense_date"] = "Podaj datę wydatku."
        if spent_on and spent_on > today:
            item_errors["expense_date"] = "Data wydatku nie może być z przyszłości."
        elif spent_on and period and not with_nights and not period[0] <= spent_on <= period[1]:
            item_errors["expense_date"] = f"Data musi przypadać w terminie podróży ({_period_text(period)})."
        description = str(entry.get("description") or "").strip()[:200]
        route_from = str(entry.get("from") or "").strip()[:120] if with_route else ""
        route_to = str(entry.get("to") or "").strip()[:120] if with_route else ""
        if with_route and (route_from or route_to):
            description = f"{route_from} - {route_to}".strip(" -")
        hotel = str(entry.get("hotel") or "").strip()[:120] if with_nights else ""
        if hotel:
            description = hotel
        nights = 1
        if with_nights and entry.get("nights") not in (None, ""):
            try:
                nights = int(entry.get("nights"))
            except (TypeError, ValueError):
                nights = 0
            if nights < 1 or nights > MAX_TRIP_DAYS:
                item_errors["nights"] = "Podaj liczbę noclegów (co najmniej 1)."
        check_in = check_out = None
        if with_nights and stage_count > 1 and not (entry.get("check_in") and entry.get("check_out")):
            item_errors["check_in"] = "Podaj daty noclegu: od i do."
        elif with_nights and (entry.get("check_in") or entry.get("check_out")):
            try:
                check_in = date.fromisoformat(str(entry.get("check_in") or ""))
                check_out = date.fromisoformat(str(entry.get("check_out") or ""))
            except ValueError:
                item_errors["check_in"] = "Podaj obie daty noclegu: od i do."
            else:
                if check_out <= check_in:
                    item_errors["check_out"] = "Koniec noclegu musi być późniejszy niż początek."
                elif (check_out - check_in).days > MAX_TRIP_DAYS:
                    item_errors["check_out"] = "Zbyt długi okres noclegu."
                elif period and (check_in < period[0] or check_out > period[1] + timedelta(days=1)):
                    item_errors["check_in"] = f"Noce z rachunku muszą przypadać w terminie podróży ({_period_text(period)})."
                else:
                    nights = (check_out - check_in).days
                    item_errors.pop("nights", None)
        if item_errors:
            errors[label] = f"Pozycja {index + 1}: {next(iter(item_errors.values()))}"
            continue
        item = {
            "description": description,
            "amount": str(amount),
            "currency": currency,
            "expense_date": spent_on.isoformat(),
        }
        if with_route:
            item["from"] = route_from
            item["to"] = route_to
        if with_nights:
            if hotel:
                item["hotel"] = hotel
            item["nights"] = nights
            if check_in and check_out:
                item["check_in"] = check_in.isoformat()
                item["check_out"] = check_out.isoformat()
        if with_place:
            item["place"] = (
                PLACE_DOMESTIC if entry.get("place") == PLACE_DOMESTIC else PLACE_FOREIGN
            )
        if len(stage_budgets) > 1 and "budget_ids" in entry:
            raw_ids = entry.get("budget_ids")
            chosen = (
                [value for value in stage_budgets if value in raw_ids]
                if isinstance(raw_ids, list)
                and all(isinstance(value, int) and not isinstance(value, bool) for value in raw_ids)
                else None
            )
            if not chosen or len(chosen) != len(set(raw_ids)):
                errors[label] = f"Pozycja {index + 1}: wskaż budżet, którego dotyczy wydatek."
                continue
            item["budget_ids"] = chosen
        items.append(item)
    return items


def _day_flags(data, field: str, size: int) -> list[bool]:
    raw = data.get(field)
    raw = raw if isinstance(raw, list) else []
    return [bool(raw[index]) if index < len(raw) else False for index in range(size)]


def _flat_lodging_day(form: dict, position: int) -> bool:
    flags = form.get("lodging_flat_days") or []
    return position < len(flags) and bool(flags[position])


def default_flat_lodging_days(req: TravelRequest, parts: list[dict], stages: list[dict]) -> list[bool]:
    total = stay_days(parts)
    nights = night_count(req.planned_start, req.planned_end)
    flat = [
        (parse_moment(stage["start"]), parse_moment(stage["end"]))
        for stage in stages or []
        if stage.get("lodging") and stage.get("lodging_mode") == TravelRequest.LODGING_FLAT
    ]
    if not flat:
        return [False] * total
    flags = []
    for part in parts:
        if not _is_stay(part):
            continue
        for index in range(part["days"]):
            middle = min(part["start"] + timedelta(days=index, hours=12), part["end"])
            flags.append(any(begin and finish and begin <= middle <= finish for begin, finish in flat))
    while sum(flags) > nights:
        flags[len(flags) - 1 - flags[::-1].index(True)] = False
    return flags


def _integer(data, field: str, errors: dict, *, maximum: int) -> int:
    raw = data.get(field)
    if raw in (None, ""):
        return 0
    try:
        value = int(raw)
    except (TypeError, ValueError):
        errors[field] = "Podaj liczbę całkowitą."
        return 0
    if value < 0 or value > maximum:
        errors[field] = f"Dozwolony zakres: 0-{maximum}."
        return 0
    return value


def _check_combined_routes(req: TravelRequest, form: dict, errors: dict) -> None:
    stages = form.get("stages") or []
    if len({stage.get("budget_id") for stage in stages}) < 2:
        return
    first, last = stages[0]["city"], stages[-1]["city"]
    home = (req.departure_city, req.return_city)
    hint = f"Podaj odcinki od miejscowości wyjazdu do: {first} oraz z: {last} do miejscowości powrotu."

    def recognized(routes: list[tuple[str, str]]) -> bool:
        found = outbound_and_return(routes, first, last, *home)
        return found is not None and bool(found[0] or found[1])

    if form.get("transport_mode") == TravelRequest.TRANSPORT_PRIVATE_CAR:
        legs = form.get("distance_legs") or []
        if not legs:
            errors["distance_legs"] = f"Delegacja łączona: rozpisz przebieg na odcinki. {hint}"
        elif not recognized([(leg["from"], leg["to"]) for leg in legs]):
            errors["distance_legs"] = f"Nie rozpoznano odcinków dojazdu i powrotu. {hint}"
    tickets = form.get("tickets") or []
    if tickets and not recognized([(item.get("from", ""), item.get("to", "")) for item in tickets]):
        errors["tickets"] = f"Nie rozpoznano biletów na dojazd i powrót (pola skąd - dokąd). {hint}"


def normalize_settlement_form(req: TravelRequest, data) -> tuple[datetime, datetime, dict]:
    if not isinstance(data, dict):
        raise ValidationError({"detail": "Oczekiwano obiektu JSON."})
    errors: dict = {}
    start = read_datetime(data, "start", errors)
    end = read_datetime(data, "end", errors)
    _validate_period(start, end, errors, "start", "end")
    if errors:
        raise ValidationError(errors)

    declared = request_stages(req)
    stage_data = data if isinstance(data.get("stages"), list) else {"stages": declared}
    known = {stage["country_name"]: stage_country(stage) for stage in declared if stage.get("country_name")}
    stages = read_stages(
        stage_data, start, end, req.destination_city, errors,
        allowed_inactive={stage["budget_id"] for stage in declared},
        foreign=req.is_foreign, known_countries=known,
    )
    if errors:
        raise ValidationError(errors)
    border_out = border_back = None
    if req.is_foreign:
        crossings = [parse_moment(stage["border_in"]) for stage in stages if stage.get("border_in")]
        border_out = crossings[0] if crossings else None
        if stages and stages[-1].get("country_name"):
            border_back = read_datetime(data, "border_back", errors)
            if border_back is not None and ((crossings and border_back <= crossings[-1]) or border_back > end):
                errors["border_back"] = (
                    "Powrót do Polski musi przypadać po wjeździe do ostatniego kraju i nie później niż powrót."
                )
        if not any(stage.get("country_name") for stage in stages):
            errors["stages"] = (
                "Wybierz inny kraj docelowy niż Polska. Jeśli podróż odbywa się tylko na terenie kraju, "
                "zmień rodzaj podróży na „Krajowa”."
            )
    if errors:
        raise ValidationError(errors)

    parts = trip_parts(req, start, end, stages, border_back)
    defaults = default_days(req, parts, stages)
    foreign_days = [part["foreign"] for part in parts for _ in range(part["days"])]
    raw_days = data.get("days") if isinstance(data.get("days"), list) else []
    days = []
    for index, fallback in enumerate(defaults):
        entry = raw_days[index] if index < len(raw_days) and isinstance(raw_days[index], dict) else None
        source = entry if entry is not None else fallback
        day = {key: bool(source.get(key)) for key in MEAL_KEYS}
        if foreign_days[index]:
            day["hospital"] = bool(source.get("hospital"))
        days.append(day)

    transport_mode = read_choice(
        data, "transport_mode", TravelRequest.TRANSPORT_CHOICES, errors, default=req.transport_mode
    )
    lodging_mode = read_choice(
        data, "lodging_mode", TravelRequest.LODGING_CHOICES, errors, default=req.lodging_mode
    )
    local_mode = read_choice(
        data, "local_transport_mode", TravelRequest.LOCAL_CHOICES, errors,
        default=req.local_transport_mode,
    )
    nights_total = night_count(start, end)
    raw_local_days = data.get("local_transport_days")
    raw_local_days = raw_local_days if isinstance(raw_local_days, list) else []
    local_days = [
        bool(raw_local_days[index]) if index < len(raw_local_days) else True
        for index in range(stay_days(parts))
    ]
    is_private_car = transport_mode == TravelRequest.TRANSPORT_PRIVATE_CAR
    period = (timezone.localtime(start).date(), timezone.localtime(end).date())
    stage_budgets = list(dict.fromkeys(stage["budget_id"] for stage in stages if stage.get("budget_id") is not None))
    legs = distance_legs(data, "distance_legs", errors, period) if is_private_car else []
    uses_vehicle = transport_mode in (
        TravelRequest.TRANSPORT_COMPANY_CAR, TravelRequest.TRANSPORT_PRIVATE_CAR
    )
    vehicle_type = ""
    km_rate = ZERO
    if is_private_car:
        vehicle_type = read_choice(
            data, "vehicle_type", TravelRequest.VEHICLE_CHOICES, errors,
            default=req.vehicle_type or TravelRequest.VEHICLE_CAR_LARGE,
        )
        km_rate = (
            req.km_rate
            if vehicle_type == req.vehicle_type and req.km_rate
            else SystemSettings.load().km_rate_for(vehicle_type)
        )
    if req.is_foreign and uses_vehicle and local_mode == TravelRequest.LOCAL_FLAT:
        errors["local_transport_mode"] = (
            "Ryczałt na dojazdy nie przysługuje przy podróży zagranicznej pojazdem."
        )
    has_home_part = any(not _is_stay(part) for part in parts)
    form = {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "border_out": border_out.isoformat() if border_out else None,
        "border_back": border_back.isoformat() if border_back else None,
        "days": days,
        "stages": stages,
        "transport_mode": transport_mode,
        "vehicle_type": vehicle_type,
        "vehicle_registration": _registration(data, errors) if is_private_car else "",
        "km_rate": str(km_rate),
        "lodging_mode": lodging_mode,
        "local_transport_mode": local_mode,
        "local_transport_days": local_days,
        "tickets": (
            _expense_items(data, "tickets", errors, with_route=True, period=period)
            if transport_mode == TravelRequest.TRANSPORT_PUBLIC else []
        ),
        "distance_legs": legs if is_private_car else [],
        "distance_km": (
            str(sum((Decimal(leg["km"]) for leg in legs), ZERO).quantize(CENT)) if legs
            else str(read_decimal(data, "distance_km", errors))
        ) if is_private_car else "0.00",
        "local_transport": (
            _expense_items(data, "local_transport", errors, stage_budgets=stage_budgets, period=period)
            if local_mode == TravelRequest.LOCAL_DOCUMENTED else []
        ),
        "lodging": (
            _expense_items(
                data, "lodging", errors, with_nights=True, with_place=has_home_part,
                stage_count=len(stages), period=period,
            )
            if lodging_mode == TravelRequest.LODGING_INVOICE else []
        ),
        "lodging_flat_days": (
            _day_flags(data, "lodging_flat_days", stay_days(parts))
            if lodging_mode in (TravelRequest.LODGING_FLAT, TravelRequest.LODGING_INVOICE)
            else [False] * stay_days(parts)
        ),
        "other": _expense_items(data, "other", errors, with_place=has_home_part, stage_budgets=stage_budgets),
        "terminal_transfers": (
            _integer(data, "terminal_transfers", errors, maximum=20)
            if req.is_foreign and not uses_vehicle else 0
        ),
        "notes": read_text(data, "notes", errors, max_length=2000),
    }
    form["lodging_flat_nights"] = sum(form["lodging_flat_days"])
    if lodging_mode != TravelRequest.LODGING_NONE and nights_total == 0:
        errors["lodging_mode"] = NO_NIGHT_MESSAGE
    elif lodging_mode == TravelRequest.LODGING_NONE and nights_total > 0:
        errors["lodging_mode"] = NIGHT_NEEDS_LODGING_MESSAGE
    elif "lodging_flat_nights" not in errors:
        invoiced = sum(int(item.get("nights") or 1) for item in form["lodging"])
        if invoiced + form["lodging_flat_nights"] > nights_total:
            errors["lodging"] = (
                f"Podróż obejmuje {nights_total} noc(y), a w rachunkach i ryczałcie wykazano "
                f"{invoiced + form['lodging_flat_nights']}. Każdą noc rozlicz tylko raz."
            )
    if req.is_foreign and form["local_transport"] and not has_home_part:
        errors["local_transport"] = (
            "Bilety na dojazdy miejscowe można rozliczyć tylko w części podróży odbywanej w Polsce."
        )
    _check_combined_routes(req, form, errors)
    if errors:
        raise ValidationError(errors)
    return start, end, form


def _expense_targets(req: TravelRequest, form: dict, parts: list[dict]) -> dict[str, list[int]]:
    main = next(i for i, part in enumerate(parts) if _is_stay(part))
    home = next((i for i, part in enumerate(parts) if not _is_stay(part)), None)
    multi_stage = len(form.get("stages") or []) > 1

    def part_at(day: str | None, hour: int) -> int | None:
        try:
            moment = timezone.make_aware(
                datetime.combine(date.fromisoformat(str(day)), time(hour)), timezone.get_current_timezone()
            )
        except ValueError:
            return None
        return next((position for position, part in enumerate(parts) if part["start"] <= moment < part["end"]), None)

    def by_place(item: dict, lodging: bool) -> int:
        if multi_stage:
            placed = part_at(item.get("check_in"), 23) if lodging else part_at(item.get("expense_date"), 12)
            if placed is not None:
                return placed
        if home is not None and item.get("place") == PLACE_DOMESTIC:
            return home
        return main

    local = main if not req.is_foreign else home
    return {
        "local_transport": [local for _ in form.get("local_transport", []) if local is not None],
        "lodging": [by_place(item, True) for item in form.get("lodging", [])],
        "other": [by_place(item, False) for item in form.get("other", [])],
    }


def _model_item(item: dict) -> dict:
    return {
        key: value for key, value in item.items()
        if key not in (
            "place", "budget_ids", "stage", "stages", "manual_stage",
            "check_in", "check_out", "from", "to", "hotel", "city",
        )
    }


def build_input_data(
    req: TravelRequest, start: datetime, end: datetime, form: dict, *,
    assume_consents: bool = False,
) -> dict:
    parts = trip_parts(req, start, end, form.get("stages"), parse_moment(form.get("border_back")))
    targets = _expense_targets(req, form, parts)
    modes = settlement_modes(req, form)
    flat_local = modes["local_transport_mode"] == TravelRequest.LOCAL_FLAT
    flat_local_eligible = flat_local
    flat_lodging_eligible = True
    documented_local = (
        modes["local_transport_mode"] == TravelRequest.LOCAL_DOCUMENTED
        and req.local_transport_documents_approved
    )
    local_days = form.get("local_transport_days") or []
    first_foreign = next((part for part in parts if part["foreign"]), None)
    domestic_rate = req.daily_allowance if not req.is_foreign else (
        req.domestic_allowance if req.domestic_allowance is not None
        else SystemSettings.load().domestic_diet_rate
    )

    segments = []
    offset = 0
    stay_position = 0
    for index, part in enumerate(parts):
        is_stay = _is_stay(part)
        days = []
        for entry in form["days"][offset:offset + part["days"]]:
            day: dict = {"meals": {key: bool(entry.get(key)) for key in MEAL_KEYS}}
            if part["foreign"] and entry.get("hospital"):
                day["hospital"] = True
            if is_stay:
                if flat_local_eligible and (stay_position >= len(local_days) or local_days[stay_position]):
                    day["local_transport_eligible"] = True
                if flat_lodging_eligible and _flat_lodging_day(form, stay_position):
                    day["lodging_eligible"] = True
                stay_position += 1
            days.append(day)
        offset += part["days"]
        country = part.get("country") or {}

        segment: dict = {
            "type": "foreign" if part["foreign"] else "domestic",
            "start": part["start"].isoformat(),
            "end": part["end"].isoformat(),
            "rate": str(country.get("daily_allowance") if part["foreign"] else domestic_rate),
            "days": days,
            "lodging_invoices": [
                {
                    **_model_item(item),
                    "nights": int(item.get("nights") or 1),
                    "over_limit_approved": req.lodging_over_limit_approved,
                }
                for item, target in zip(form["lodging"], targets["lodging"])
                if target == index
            ],
            "other_expenses": [
                _model_item(item)
                for item, target in zip(form["other"], targets["other"])
                if target == index
            ],
        }
        if part["label"]:
            segment["label"] = part["label"]
        if part["foreign"]:
            exchange_date = min(timezone.localtime(start).date(), timezone.localdate())
            segment.update(
                country=country["country_name"],
                currency=country["currency"],
                exchange_date=exchange_date.isoformat(),
                lodging_limit=str(country.get("lodging_limit") or ZERO),
                terminal_transfers=form["terminal_transfers"] if part is first_foreign else 0,
            )
        elif is_stay and flat_local:
            segment["local_transport_mode"] = "flat"
        else:
            segment["local_transport_mode"] = "documents"
            if documented_local:
                segment["local_transport_costs"] = [
                    _model_item(item)
                    for item, target in zip(form["local_transport"], targets["local_transport"])
                    if target == index
                ]
        segments.append(segment)

    transport: dict = {
        "mode": "documents",
        "tickets": [_model_item(item) for item in form["tickets"]],
    }
    if modes["transport_mode"] == TravelRequest.TRANSPORT_PRIVATE_CAR:
        transport["private_vehicle"] = bool(req.private_vehicle_approved or assume_consents)
        transport["vehicles"] = {
            VEHICLE_KEYS[modes["vehicle_type"]]: {
                "distance_km": form["distance_km"],
                "rate_per_km": str(modes["km_rate"]),
                "max_rate_per_km": str(modes["km_rate"]),
            }
        }

    return {
        "segments": segments,
        "transport": transport,
        "advance": str(req.advance_amount),
    }


EXPENSE_GROUPS = (
    ("tickets", "Przejazd", None),
    ("local_transport", "Dojazd miejscowy", "local_transport_costs"),
    ("lodging", "Nocleg", "lodging_invoices"),
    ("other", "Inny wydatek", "other_expenses"),
)


def expense_rows(req: TravelRequest, form: dict, fx_snapshot: list[dict] | None) -> list[dict]:
    if not form or not form.get("start") or not form.get("end"):
        return []
    parts = form_parts(req, form)
    targets = _expense_targets(req, form, parts)
    snapshots = {snapshot.get("category"): snapshot for snapshot in fx_snapshot or []}
    counters: dict[str, int] = {}
    rows = []
    for key, label, field in EXPENSE_GROUPS:
        items = form.get(key, [])
        placed = targets.get(key, [None] * len(items))
        for index, (item, target) in enumerate(zip(items, placed)):
            prefix = "transport.tickets" if field is None else f"segments[{target}].{field}"
            position = counters.get(prefix, 0)
            counters[prefix] = position + 1
            snapshot = snapshots.get(f"{prefix}[{position}]", {})
            rows.append(
                {
                    "key": f"{key}:{index}",
                    "segment": target,
                    "position": position,
                    "group": key,
                    "label": label,
                    "description": item.get("description") or "",
                    "expense_date": item.get("expense_date"),
                    "amount": item.get("amount"),
                    "currency": item.get("currency", "PLN"),
                    "nights": item.get("nights"),
                    "check_in": item.get("check_in"),
                    "check_out": item.get("check_out"),
                    "budget_ids": item.get("budget_ids"),
                    "place": (
                        None if field is None or len(parts) == 1
                        else PLACE_FOREIGN if parts[target]["foreign"] else PLACE_DOMESTIC
                    ),
                    "rate": snapshot.get("rate") if snapshot.get("table_number") else None,
                    "table_number": snapshot.get("table_number"),
                    "amount_pln": snapshot.get("converted_amount_pln"),
                }
            )
    return rows


def invoice_over_limit(row: dict, segments: list[dict]) -> bool:
    target = row.get("segment")
    segment = segments[target] if isinstance(target, int) and target < len(segments) else None
    if row.get("group") != "lodging" or not segment:
        return False
    if segment.get("type") == "foreign":
        per_night = Decimal(str(segment.get("lodging_limit") or 0))
    else:
        per_night = 20 * Decimal(str(segment.get("rate") or 0))
    amount = row["amount_pln"] if row.get("amount_pln") is not None else row.get("amount")
    return Decimal(str(amount or "0")) > per_night * int(row.get("nights") or 1)


def lodging_exceeds_limit(rows: list[dict], calculation_input: dict | None) -> bool:
    segments = (calculation_input or {}).get("segments") or []
    return any(invoice_over_limit(row, segments) for row in rows)


def diet_parts(req: TravelRequest, form: dict, result: dict) -> list[dict]:
    segments = (result or {}).get("segments") or []
    if not form or not segments:
        return []
    parts = form_parts(req, form)
    if len(parts) != len(segments):
        return []
    meal_days = form.get("days", [])
    rows = []
    offset = 0
    for part, segment in zip(parts, segments):
        rows.append(
            {
                "key": part["key"],
                "label": part["label"],
                "foreign": part["foreign"],
                "start": part["start"].isoformat(),
                "end": part["end"].isoformat(),
                "t_hours": segment["t_hours"],
                "q": segment["q"],
                "n": segment["n"],
                "days": [
                    {
                        "day": day["day"],
                        "a_j": day["a_j"],
                        "meals": {key: bool(entry.get(key)) for key in MEAL_KEYS},
                        "hospital": bool(entry.get("hospital")),
                    }
                    for position, day in enumerate(segment["days"])
                    for entry in [
                        meal_days[offset + position] if offset + position < len(meal_days) else NO_MEALS
                    ]
                ],
            }
        )
        offset += part["days"]
    return rows


def compute_settlement(req: TravelRequest, start: datetime, end: datetime, form: dict) -> dict:
    input_data = build_input_data(req, start, end, form)
    try:
        calculation_input, fx_snapshot, result = evaluate_input(input_data)
    except NBPConnectionError as exc:
        raise RatesUnavailable() from exc
    except (NBPError, ValueError) as exc:
        raise ValidationError({"detail": str(exc)}) from exc
    return {
        "input_data": input_data,
        "calculation_input": calculation_input,
        "fx_snapshot": fx_snapshot,
        "result": result,
    }


def get_settlement(req: TravelRequest) -> Settlement | None:
    try:
        return req.settlement
    except Settlement.DoesNotExist:
        return None


def store_settlement(req: TravelRequest, start: datetime, end: datetime, form: dict, computed: dict | None) -> Settlement:
    settlement = get_settlement(req) or Settlement(request=req)
    settlement.actual_start = start
    settlement.actual_end = end
    if settlement.form_data != form:
        settlement.expense_assignments = {}
        settlement.extra_budget_ids = []
    settlement.form_data = form
    computed = computed or {"input_data": {}, "calculation_input": {}, "fx_snapshot": [], "result": {}}
    settlement.input_data = computed["input_data"]
    settlement.calculation_input = computed["calculation_input"]
    settlement.fx_snapshot = computed["fx_snapshot"]
    settlement.result = computed["result"]
    return settlement
