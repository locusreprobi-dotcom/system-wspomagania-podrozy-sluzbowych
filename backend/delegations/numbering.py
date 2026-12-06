from __future__ import annotations

from datetime import datetime

from django.utils import timezone

from .models import Settlement, TravelRequest

NUMBERED_STATUSES = (
    TravelRequest.STATUS_SUBMITTED,
    TravelRequest.STATUS_APPROVED,
    TravelRequest.STATUS_REJECTED,
    TravelRequest.STATUS_CANCELLED,
)

Month = tuple[int, int]


def month_of(moment: datetime) -> Month:
    local = timezone.localtime(moment)
    return local.year, local.month


def month_of_number(number: str) -> Month | None:
    parts = (number or "").split("/")
    if len(parts) not in (4, 5) or not parts[1].isdigit() or not parts[2].isdigit():
        return None
    return int(parts[1]), int(parts[2])


def months_of(req: TravelRequest, previous_number: str = "") -> set[Month]:
    months = {month_of_number(previous_number)}
    if req.status in NUMBERED_STATUSES and req.planned_start:
        months.add(month_of(req.planned_start))
    return {month for month in months if month}


def renumber(months: set[Month]) -> None:
    zone = timezone.get_current_timezone()
    for year, month in sorted(months):
        start = timezone.make_aware(datetime(year, month, 1), zone)
        end = timezone.make_aware(
            datetime(year + month // 12, month % 12 + 1, 1), zone
        )
        rows = list(
            TravelRequest.objects.select_for_update()
            .filter(status__in=NUMBERED_STATUSES, planned_start__gte=start, planned_start__lt=end)
            .order_by("planned_start", "submitted_at", "pk")
        )
        settled = set(
            Settlement.objects.filter(request__in=rows, status=Settlement.STATUS_APPROVED)
            .values_list("request_id", flat=True)
        )
        taken = {row.number for row in rows if row.pk in settled and row.number}
        for position, row in enumerate(rows, start=1):
            if row.pk in settled and row.number:
                continue
            number = f"DEL/{year}/{month:02d}/{position:03d}"
            suffix = 0
            while number in taken:
                suffix += 1
                number = f"DEL/{year}/{month:02d}/{position:03d}/{suffix}"
            taken.add(number)
            if row.number != number:
                TravelRequest.objects.filter(pk=row.pk).update(number=number)
