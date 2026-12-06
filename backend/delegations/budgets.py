from .models import Budget, Settlement, TripStage


def serialize_budget(budget: Budget) -> dict:
    return {
        "id": budget.pk,
        "name": budget.name,
        "kind": budget.kind,
        "kind_label": budget.get_kind_display(),
        "client_name": budget.client_name,
        "client_location": budget.client_location,
        "is_active": budget.is_active,
    }


def apply_budget_data(budget: Budget, data, errors: dict) -> None:
    name = str(data.get("name") or "").strip()
    kind = data.get("kind") or Budget.KIND_PROJECT
    client_name = str(data.get("client_name") or "").strip()
    client_location = str(data.get("client_location") or "").strip()
    if not name:
        errors["name"] = "Podaj nazwę budżetu."
    elif len(name) > 150:
        errors["name"] = "Maksymalnie 150 znaków."
    else:
        duplicate = Budget.objects.filter(name__iexact=name)
        if budget.pk:
            duplicate = duplicate.exclude(pk=budget.pk)
        if duplicate.exists():
            errors["name"] = "Budżet o tej nazwie już istnieje."
    if kind not in dict(Budget.KIND_CHOICES):
        errors["kind"] = "Niepoprawna wartość."
        kind = Budget.KIND_PROJECT
    if kind == Budget.KIND_PROJECT:
        if not client_name:
            errors["client_name"] = "Podaj klienta, dla którego realizowany jest projekt."
    else:
        client_name = ""
        client_location = ""
    if len(client_name) > 150:
        errors["client_name"] = "Maksymalnie 150 znaków."
    if len(client_location) > 150:
        errors["client_location"] = "Maksymalnie 150 znaków."
    budget.name = name
    budget.kind = kind
    budget.client_name = client_name
    budget.client_location = client_location
    budget.is_active = bool(data.get("is_active", True))


def budget_in_use(budget: Budget) -> bool:
    if TripStage.objects.filter(budget=budget).exists():
        return True
    for form in Settlement.objects.values_list("form_data", flat=True):
        if any(stage.get("budget_id") == budget.pk for stage in (form or {}).get("stages") or []):
            return True
    return False
