from decimal import Decimal

from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response

from accounts.permissions import IsAdminRole, IsEmployeeRole
from accounts.roles import ROLE_ADMIN, get_role
from integrations.models import CountryAllowance
from integrations.serializers import serialize_allowance

from . import allocation, budgets, numbering, stages
from .models import Budget, Settlement, SystemSettings, TravelRequest
from .parsing import read_decimal, read_text
from .pdf import render_settlement_pdf
from .serializers import (
    serialize_request,
    serialize_settings,
    serialize_settlement_form,
)
from .services import (
    apply_request_data,
    compute_settlement,
    estimate_request,
    get_settlement,
    normalize_settlement_form,
    store_settlement,
)

REQUESTS = TravelRequest.objects.select_related(
    "owner", "reviewed_by", "cancelled_by", "settlement__reviewed_by"
).prefetch_related("stages")


def _is_admin(request) -> bool:
    return get_role(request.user) == ROLE_ADMIN


def _require_employee(request) -> None:
    permission = IsEmployeeRole()
    if not permission.has_permission(request, None):
        raise PermissionDenied(permission.message)


def _conflict(message: str):
    raise ValidationError({"detail": message})


def _check_advance(req: TravelRequest) -> None:
    total = (req.estimate or {}).get("total")
    if total is not None and req.advance_amount > Decimal(str(total)):
        raise ValidationError(
            {"advance_amount": f"Zaliczka nie może być większa niż szacowany koszt podróży ({total} PLN)."}
        )


def _get_request(request, pk, *, owner_only: bool = False) -> TravelRequest:
    req = get_object_or_404(REQUESTS, pk=pk)
    if req.owner_id == request.user.id:
        return req
    if owner_only or not _is_admin(request) or req.status == TravelRequest.STATUS_DRAFT:
        raise Http404
    return req


@api_view(["GET"])
def reference(request):
    return Response(
        {
            "settings": serialize_settings(SystemSettings.load()),
            "countries": [
                serialize_allowance(row)
                for row in CountryAllowance.objects.filter(is_active=True)
            ],
            "budgets": [
                budgets.serialize_budget(row) for row in Budget.objects.filter(is_active=True)
            ],
        }
    )


@api_view(["GET", "POST"])
def budgets_list(request):
    if request.method == "GET":
        rows = Budget.objects.all()
        if not (_is_admin(request) and request.query_params.get("all")):
            rows = rows.filter(is_active=True)
        return Response([budgets.serialize_budget(row) for row in rows])

    if not _is_admin(request):
        raise PermissionDenied("Ta operacja wymaga uprawnień administratora.")
    budget = Budget()
    errors: dict = {}
    budgets.apply_budget_data(budget, request.data, errors)
    if errors:
        raise ValidationError(errors)
    budget.save()
    return Response(budgets.serialize_budget(budget), status=status.HTTP_201_CREATED)


@api_view(["PUT", "DELETE"])
@permission_classes([IsAdminRole])
def budget_detail(request, pk):
    budget = get_object_or_404(Budget, pk=pk)
    if request.method == "DELETE":
        if budgets.budget_in_use(budget):
            budget.is_active = False
            budget.save()
            return Response({**budgets.serialize_budget(budget), "archived": True})
        budget.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    errors: dict = {}
    budgets.apply_budget_data(budget, request.data, errors)
    if errors:
        raise ValidationError(errors)
    budget.save()
    return Response(budgets.serialize_budget(budget))


@api_view(["GET", "PUT"])
def system_settings(request):
    obj = SystemSettings.load()
    if request.method == "GET":
        return Response(serialize_settings(obj))
    if not _is_admin(request):
        raise PermissionDenied("Ta operacja wymaga uprawnień administratora.")

    errors: dict = {}
    obj.company_name = read_text(request.data, "company_name", errors, max_length=200)
    obj.domestic_diet_rate = read_decimal(request.data, "domestic_diet_rate", errors)
    for field in ("km_rate_car_small", "km_rate_car_large", "km_rate_motorcycle", "km_rate_moped"):
        setattr(obj, field, read_decimal(request.data, field, errors, places=4))
    if not errors and obj.domestic_diet_rate <= 0:
        errors["domestic_diet_rate"] = "Stawka diety musi być większa od zera."
    if errors:
        raise ValidationError(errors)
    obj.save()
    return Response(serialize_settings(obj))


@api_view(["GET", "POST"])
@permission_classes([IsEmployeeRole])
def requests_list(request):
    if request.method == "GET":
        rows = REQUESTS.filter(owner=request.user)
        return Response([serialize_request(row) for row in rows])

    req = TravelRequest(owner=request.user)
    apply_request_data(req, request.data)
    req.estimate = estimate_request(req)
    _check_advance(req)
    with transaction.atomic():
        req.save()
        stages.save_stages(req)
    return Response(serialize_request(req), status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsEmployeeRole])
def request_estimate(request):
    req = TravelRequest(owner=request.user)
    apply_request_data(req, request.data, for_estimate=True)
    return Response(estimate_request(req))


@api_view(["GET", "PUT", "DELETE"])
def request_detail(request, pk):
    if request.method == "GET":
        return Response(serialize_request(_get_request(request, pk), full=True))

    _require_employee(request)
    req = _get_request(request, pk, owner_only=True)
    if request.method == "DELETE":
        if not req.is_editable:
            _conflict("Usunąć można tylko wniosek roboczy lub odrzucony.")
        with transaction.atomic():
            months = numbering.months_of(req, req.number)
            req.delete()
            numbering.renumber(months)
        return Response(status=status.HTTP_204_NO_CONTENT)

    if not req.is_editable:
        _conflict("Tego wniosku nie można już edytować.")
    previous_number = req.number
    apply_request_data(req, request.data)
    req.estimate = estimate_request(req)
    _check_advance(req)
    with transaction.atomic():
        req.save()
        stages.save_stages(req)
        numbering.renumber(numbering.months_of(req, previous_number))
    return Response(serialize_request(REQUESTS.get(pk=req.pk), full=True))


@api_view(["POST"])
@permission_classes([IsEmployeeRole])
def request_submit(request, pk):
    req = _get_request(request, pk, owner_only=True)
    if not req.is_editable:
        _conflict("Ten wniosek został już złożony.")
    req.estimate = estimate_request(req)
    _check_advance(req)
    req.status = TravelRequest.STATUS_SUBMITTED
    req.submitted_at = timezone.now()
    with transaction.atomic():
        req.save()
        numbering.renumber(numbering.months_of(req, req.number))
    return Response(serialize_request(REQUESTS.get(pk=req.pk), full=True))


@api_view(["POST"])
@permission_classes([IsEmployeeRole])
def request_withdraw(request, pk):
    with transaction.atomic():
        req = _get_request(request, pk, owner_only=True)
        req = TravelRequest.objects.select_for_update().get(pk=req.pk)
        if req.status != TravelRequest.STATUS_SUBMITTED:
            _conflict("Wycofać można tylko wniosek oczekujący na akceptację.")
        req.status = TravelRequest.STATUS_DRAFT
        req.submitted_at = None
        previous_number, req.number = req.number, ""
        req.save()
        numbering.renumber(numbering.months_of(req, previous_number))
    return Response(serialize_request(REQUESTS.get(pk=pk), full=True))


@api_view(["POST"])
def request_cancel(request, pk):
    errors: dict = {}
    reason = read_text(request.data, "reason", errors, required=True, max_length=2000)
    if errors:
        raise ValidationError({"reason": errors["reason"] if "Maksymalnie" in errors["reason"] else "Podaj powód anulowania."})
    with transaction.atomic():
        req = _get_request(request, pk)
        req = TravelRequest.objects.select_for_update().get(pk=req.pk)
        is_owner = req.owner_id == request.user.id
        if req.status != TravelRequest.STATUS_APPROVED:
            _conflict("Anulować można tylko zaakceptowaną delegację - wniosek roboczy lub odrzucony usuń, a złożony wycofaj.")
        settlement = get_settlement(req)
        if settlement is not None and settlement.status == Settlement.STATUS_APPROVED:
            _conflict("Delegacja jest już rozliczona - nie można jej anulować.")
        if not _is_admin(request) and (
            not is_owner or (settlement is not None and settlement.status == Settlement.STATUS_SUBMITTED)
        ):
            _conflict("Rozliczenie czeka na akceptację - o anulowanie poproś administratora.")
        req.status = TravelRequest.STATUS_CANCELLED
        req.cancelled_by = request.user
        req.cancelled_at = timezone.now()
        req.cancel_reason = reason
        req.save()
    return Response(serialize_request(REQUESTS.get(pk=pk), full=True))


def _settlement_request(request, pk) -> TravelRequest:
    req = _get_request(request, pk, owner_only=True)
    if req.status != TravelRequest.STATUS_APPROVED:
        _conflict("Rozliczyć można tylko zaakceptowany wniosek.")
    return req


def _editable_settlement(req: TravelRequest) -> None:
    settlement = get_settlement(req)
    if settlement is not None and not settlement.is_editable:
        _conflict("To rozliczenie zostało już złożone.")


@api_view(["GET", "PUT"])
@permission_classes([IsEmployeeRole])
def settlement_form(request, pk):
    req = _settlement_request(request, pk)
    if request.method == "GET":
        return Response(serialize_settlement_form(req))

    _editable_settlement(req)
    start, end, form = normalize_settlement_form(req, request.data)
    calculation_error = None
    try:
        computed = compute_settlement(req, start, end, form)
    except APIException as exc:
        computed = None
        detail = exc.detail
        calculation_error = str(detail.get("detail", detail) if isinstance(detail, dict) else detail)
    settlement = store_settlement(req, start, end, form, computed)
    settlement.save()
    req.settlement = settlement
    return Response({**serialize_settlement_form(req), "calculation_error": calculation_error})


@api_view(["POST"])
@permission_classes([IsEmployeeRole])
def settlement_preview(request, pk):
    req = _settlement_request(request, pk)
    start, end, form = normalize_settlement_form(req, request.data)
    computed = compute_settlement(req, start, end, form)
    return Response({"result": computed["result"], "fx_snapshot": computed["fx_snapshot"], "form": form})


@api_view(["POST"])
@permission_classes([IsEmployeeRole])
def settlement_submit(request, pk):
    req = _settlement_request(request, pk)
    _editable_settlement(req)
    start, end, form = normalize_settlement_form(req, request.data)
    if end > timezone.now():
        raise ValidationError({"end": "Rozliczenie można złożyć po zakończeniu podróży."})
    computed = compute_settlement(req, start, end, form)
    settlement = store_settlement(req, start, end, form, computed)
    settlement.status = Settlement.STATUS_SUBMITTED
    settlement.submitted_at = timezone.now()
    settlement.save()
    req.settlement = settlement
    return Response(serialize_settlement_form(req))


def _decision(request) -> tuple[bool, str]:
    decision = request.data.get("decision")
    comment = str(request.data.get("comment") or "").strip()[:2000]
    if decision not in ("approve", "reject"):
        raise ValidationError({"decision": "Wybierz: akceptacja albo odrzucenie."})
    if decision == "reject" and not comment:
        raise ValidationError({"comment": "Podaj powód odrzucenia."})
    return decision == "approve", comment


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_requests(request):
    rows = REQUESTS.exclude(status=TravelRequest.STATUS_DRAFT)
    wanted = request.query_params.get("status")
    if wanted:
        rows = rows.filter(status=wanted)
    return Response([serialize_request(row) for row in rows.order_by("-submitted_at")])


@api_view(["POST"])
@permission_classes([IsAdminRole])
def admin_request_decision(request, pk):
    approve, comment = _decision(request)
    with transaction.atomic():
        req = get_object_or_404(TravelRequest.objects.select_for_update(), pk=pk)
        if req.status != TravelRequest.STATUS_SUBMITTED:
            _conflict("Ten wniosek nie oczekuje na decyzję.")
        req.status = TravelRequest.STATUS_APPROVED if approve else TravelRequest.STATUS_REJECTED
        req.lodging_over_limit_approved = bool(
            approve
            and req.lodging_mode == TravelRequest.LODGING_INVOICE
            and request.data.get("lodging_over_limit_approved")
        )
        req.private_vehicle_approved = bool(
            approve
            and req.transport_mode == TravelRequest.TRANSPORT_PRIVATE_CAR
            and request.data.get("private_vehicle_approved")
        )
        req.local_transport_documents_approved = bool(
            approve
            and req.local_transport_mode == TravelRequest.LOCAL_DOCUMENTED
            and request.data.get("local_transport_documents_approved")
        )
        req.reviewed_by = request.user
        req.reviewed_at = timezone.now()
        req.review_comment = comment
        req.save()
    return Response(serialize_request(REQUESTS.get(pk=pk), full=True))


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_settlements(request):
    rows = REQUESTS.filter(settlement__isnull=False).exclude(
        settlement__status=Settlement.STATUS_DRAFT
    ).exclude(status=TravelRequest.STATUS_CANCELLED)
    wanted = request.query_params.get("status")
    if wanted:
        rows = rows.filter(settlement__status=wanted)
    return Response(
        [serialize_request(row) for row in rows.order_by("-settlement__submitted_at")]
    )


@api_view(["POST"])
@permission_classes([IsAdminRole])
def admin_settlement_consents(request, pk):
    with transaction.atomic():
        settlement = get_object_or_404(
            Settlement.objects.select_for_update().select_related("request"), request_id=pk
        )
        req = settlement.request
        if settlement.status != Settlement.STATUS_SUBMITTED:
            _conflict("Zgody można zmienić tylko w rozliczeniu oczekującym na decyzję.")
        if req.status == TravelRequest.STATUS_CANCELLED:
            _conflict("Delegacja jest anulowana - rozliczenia nie można już rozpatrywać.")
        for field in (
            "private_vehicle_approved",
            "lodging_over_limit_approved",
            "local_transport_documents_approved",
        ):
            if field in request.data:
                setattr(req, field, bool(request.data.get(field)))
        computed = compute_settlement(
            req, settlement.actual_start, settlement.actual_end, settlement.form_data
        )
        req.save()
        settlement.input_data = computed["input_data"]
        settlement.calculation_input = computed["calculation_input"]
        settlement.fx_snapshot = computed["fx_snapshot"]
        settlement.result = computed["result"]
        settlement.save()
    return Response(serialize_request(REQUESTS.get(pk=pk), full=True))


def _ensure_allocation_editable(settlement: Settlement) -> None:
    if settlement.status == Settlement.STATUS_APPROVED:
        _conflict("Rozliczenie jest zaakceptowane - podziału na budżety nie można już zmieniać.")
    if settlement.request.status == TravelRequest.STATUS_CANCELLED:
        _conflict("Delegacja jest anulowana - podziału na budżety nie można zmieniać.")


@api_view(["POST"])
@permission_classes([IsAdminRole])
def admin_settlement_budgets(request, pk):
    with transaction.atomic():
        settlement = get_object_or_404(
            Settlement.objects.select_for_update().select_related("request"), request_id=pk
        )
        if settlement.status == Settlement.STATUS_DRAFT:
            _conflict("Rozliczenie nie zostało jeszcze złożone.")
        _ensure_allocation_editable(settlement)
        errors: dict = {}
        allocation.apply_admin_budgets(settlement, request.data, errors)
        if errors:
            raise ValidationError(errors)
        settlement.save()
    return Response(serialize_request(REQUESTS.get(pk=pk), full=True))


@api_view(["POST"])
@permission_classes([IsAdminRole])
def admin_settlement_allocation(request, pk):
    with transaction.atomic():
        settlement = get_object_or_404(
            Settlement.objects.select_for_update().select_related("request"), request_id=pk
        )
        if settlement.status == Settlement.STATUS_DRAFT:
            _conflict("Rozliczenie nie zostało jeszcze złożone.")
        _ensure_allocation_editable(settlement)
        errors: dict = {}
        assignments = allocation.read_assignments(request.data, settlement, errors)
        if errors:
            raise ValidationError(errors)
        settlement.expense_assignments = assignments
        settlement.save()
    return Response(serialize_request(REQUESTS.get(pk=pk), full=True))


@api_view(["POST"])
@permission_classes([IsAdminRole])
def admin_settlement_decision(request, pk):
    approve, comment = _decision(request)
    with transaction.atomic():
        settlement = get_object_or_404(
            Settlement.objects.select_for_update().select_related("request"), request_id=pk
        )
        if settlement.status != Settlement.STATUS_SUBMITTED:
            _conflict("To rozliczenie nie oczekuje na decyzję.")
        if settlement.request.status == TravelRequest.STATUS_CANCELLED:
            _conflict("Delegacja jest anulowana - rozliczenia nie można już rozpatrywać.")
        settlement.status = Settlement.STATUS_APPROVED if approve else Settlement.STATUS_REJECTED
        settlement.reviewed_by = request.user
        settlement.reviewed_at = timezone.now()
        settlement.review_comment = comment
        settlement.save()
    return Response(serialize_request(REQUESTS.get(pk=pk), full=True))


def _approved_settlement(request, pk) -> tuple[TravelRequest, Settlement]:
    req = _get_request(request, pk)
    settlement = get_settlement(req)
    if settlement is None or settlement.status != Settlement.STATUS_APPROVED:
        _conflict("Dokument jest dostępny po zaakceptowaniu rozliczenia.")
    return req, settlement


def _file_name(req: TravelRequest, extension: str) -> str:
    return f"{req.number.replace('/', '-')}.{extension}"


@api_view(["GET"])
def settlement_pdf(request, pk):
    req, settlement = _approved_settlement(request, pk)
    response = HttpResponse(
        render_settlement_pdf(req, settlement, SystemSettings.load()),
        content_type="application/pdf",
    )
    response["Content-Disposition"] = f'attachment; filename="{_file_name(req, "pdf")}"'
    return response
