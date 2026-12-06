from decimal import Decimal

from .allocation import compute_allocation
from .models import Settlement, SystemSettings, TravelRequest
from .services import (
    default_settlement_form,
    diet_parts,
    expense_rows,
    get_settlement,
    lodging_exceeds_limit,
    settlement_modes,
)
from .stages import request_stages, serialize_stages


def _fixed(value, places: int = 2) -> str:
    return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-places)))


def _iso(value):
    return value.isoformat() if value else None


def _person(user):
    if user is None:
        return None
    return {
        "id": user.pk,
        "username": user.username,
        "full_name": user.get_full_name() or user.username,
    }


def stage_of(req: TravelRequest, settlement: Settlement | None) -> str:
    if req.status == TravelRequest.STATUS_DRAFT:
        return "request_draft"
    if req.status == TravelRequest.STATUS_SUBMITTED:
        return "request_submitted"
    if req.status == TravelRequest.STATUS_REJECTED:
        return "request_rejected"
    if req.status == TravelRequest.STATUS_CANCELLED:
        return "cancelled"
    if settlement is None:
        return "to_settle"
    if settlement.status == Settlement.STATUS_APPROVED:
        return "closed"
    return f"settlement_{settlement.status}"


def serialize_settings(obj: SystemSettings) -> dict:
    return {
        "company_name": obj.company_name,
        "domestic_diet_rate": _fixed(obj.domestic_diet_rate),
        "km_rate_car_small": _fixed(obj.km_rate_car_small, 4),
        "km_rate_car_large": _fixed(obj.km_rate_car_large, 4),
        "km_rate_motorcycle": _fixed(obj.km_rate_motorcycle, 4),
        "km_rate_moped": _fixed(obj.km_rate_moped, 4),
    }


def serialize_settlement(settlement: Settlement, *, full: bool = False) -> dict:
    result = settlement.result or {}
    data = {
        "id": settlement.pk,
        "status": settlement.status,
        "actual_start": _iso(settlement.actual_start),
        "actual_end": _iso(settlement.actual_end),
        "totals": result.get("totals_pln"),
        "balance_status": result.get("balance_status"),
        "submitted_at": _iso(settlement.submitted_at),
        "reviewed_by": _person(settlement.reviewed_by),
        "reviewed_at": _iso(settlement.reviewed_at),
        "review_comment": settlement.review_comment,
    }
    if full:
        modes = settlement_modes(settlement.request, settlement.form_data)
        expenses = expense_rows(settlement.request, settlement.form_data, settlement.fx_snapshot)
        data.update(
            modes={**modes, "km_rate": _fixed(modes["km_rate"], 4)},
            form=settlement.form_data,
            result=result or None,
            fx_snapshot=settlement.fx_snapshot,
            expenses=expenses,
            lodging_exceeds_limit=lodging_exceeds_limit(expenses, settlement.calculation_input),
            diet_parts=diet_parts(settlement.request, settlement.form_data, result),
            stages=serialize_stages((settlement.form_data or {}).get("stages") or []),
            allocation=compute_allocation(settlement.request, settlement),
        )
    return data


def serialize_request(req: TravelRequest, *, full: bool = False) -> dict:
    settlement = get_settlement(req)
    return {
        "id": req.pk,
        "number": req.number,
        "status": req.status,
        "stage": stage_of(req, settlement),
        "owner": _person(req.owner),
        "purpose": req.purpose,
        "departure_city": req.departure_city,
        "return_city": req.return_city,
        "destination_city": req.destination_city,
        "trip_type": req.trip_type,
        "country_name": req.country_name,
        "currency": req.currency,
        "daily_allowance": _fixed(req.daily_allowance),
        "lodging_limit": _fixed(req.lodging_limit) if req.lodging_limit is not None else None,
        "planned_start": _iso(req.planned_start),
        "planned_end": _iso(req.planned_end),
        "stages": serialize_stages(request_stages(req)),
        "planned_border_back": _iso(req.planned_border_back),
        "domestic_allowance": (
            _fixed(req.domestic_allowance) if req.domestic_allowance is not None else None
        ),
        "transport_mode": req.transport_mode,
        "transport_mode_label": req.get_transport_mode_display(),
        "vehicle_type": req.vehicle_type,
        "vehicle_type_label": req.get_vehicle_type_display() if req.vehicle_type else "",
        "vehicle_registration": req.vehicle_registration,
        "planned_distance_km": _fixed(req.planned_distance_km),
        "planned_distance_legs": req.planned_distance_legs or [],
        "km_rate": _fixed(req.km_rate, 4),
        "lodging_mode": req.lodging_mode,
        "lodging_over_limit_approved": req.lodging_over_limit_approved,
        "private_vehicle_approved": req.private_vehicle_approved,
        "local_transport_documents_approved": req.local_transport_documents_approved,
        "local_transport_mode": req.local_transport_mode,
        "local_transport_mode_label": req.get_local_transport_mode_display(),
        "meals": {
            "breakfast": req.meals_breakfast,
            "lunch": req.meals_lunch,
            "dinner": req.meals_dinner,
        },
        "advance_amount": _fixed(req.advance_amount),
        "planned_transport_cost": _fixed(req.planned_transport_cost),
        "planned_lodging_cost": _fixed(req.planned_lodging_cost),
        "planned_other_cost": _fixed(req.planned_other_cost),
        "planned_other_items": req.planned_other_items or [],
        "estimate": req.estimate or None,
        "notes": req.notes,
        "submitted_at": _iso(req.submitted_at),
        "reviewed_by": _person(req.reviewed_by),
        "reviewed_at": _iso(req.reviewed_at),
        "review_comment": req.review_comment,
        "cancelled_by": _person(req.cancelled_by),
        "cancelled_at": _iso(req.cancelled_at),
        "cancel_reason": req.cancel_reason,
        "settlement": serialize_settlement(settlement, full=full) if settlement else None,
    }


def serialize_settlement_form(req: TravelRequest) -> dict:
    settlement = get_settlement(req)
    return {
        "request": serialize_request(req),
        "settlement": serialize_settlement(settlement, full=True) if settlement else None,
        "form": settlement.form_data if settlement else default_settlement_form(req),
    }
