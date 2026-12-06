from datetime import date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from html import escape
from io import BytesIO
from pathlib import Path

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.calculations import domestic_diet, foreign_diet

from .allocation import compute_allocation, item_amount, round_fraction
from .models import Settlement, SystemSettings, TravelRequest
from .services import PART_TRIP, diet_parts, expense_rows, lodging_exceeds_limit, settlement_modes


FONT_DIR = Path(__file__).resolve().parent / "fonts"
FONT_REGULAR_PATH = FONT_DIR / "Roboto-Regular.ttf"
FONT_BOLD_PATH = FONT_DIR / "Roboto-Bold.ttf"
FONT_REGULAR_NAME = "Roboto"
FONT_BOLD_NAME = "Roboto-Bold"

pdfmetrics.registerFont(TTFont(FONT_REGULAR_NAME, str(FONT_REGULAR_PATH)))
pdfmetrics.registerFont(TTFont(FONT_BOLD_NAME, str(FONT_BOLD_PATH)))

BORDER_COLOR = colors.black
HEADER_FILL = colors.HexColor("#F2F2F2")

FONT_SIZE_SMALL = 8
FONT_SIZE_BASE = 9

PAGE_WIDTH = 174 * mm
CATEGORY_LABELS = {
    "D": "Dieta",
    "P": "Przejazdy",
    "K": "Dojazdy środkami komunikacji miejskiej",
    "N": "Noclegi",
    "W": "Inne wydatki",
}
MEAL_LABELS = (("breakfast", "śniadanie"), ("lunch", "obiad"), ("dinner", "kolacja"))
ZERO = Decimal("0.00")


def _money_text(value) -> str:
    amount = round_fraction(value) if isinstance(value, Fraction) else Decimal(str(value or "0"))
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",")


def _amount(value, currency="PLN"):
    return f"{_money_text(value)} {currency}"


def _pln(value):
    return _amount(value)


def _number(value):
    text = f"{Decimal(str(value or '0')):f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")


def _percent(value: Fraction) -> str:
    hundred = value * 100
    if hundred.denominator == 1:
        return f"{hundred.numerator}%"
    return f"{_number(round_fraction(hundred).normalize())}%"


def _day(value):
    if isinstance(value, datetime):
        return _local(value).strftime("%d.%m.%Y")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    try:
        return date.fromisoformat(str(value)).strftime("%d.%m.%Y")
    except ValueError:
        return str(value or "-")


def _local(value):
    if isinstance(value, str):
        value = parse_datetime(value)
    if value is not None and timezone.is_aware(value):
        value = timezone.localtime(value)
    return value


def _when(value):
    value = _local(value)
    if value is None:
        return "-"
    return value.strftime("%d.%m.%Y %H:%M")


def _name(user):
    if user is None:
        return "-"
    return user.get_full_name() or user.username


def _fraction(value) -> Fraction:
    return Fraction(Decimal(str(value or "0")))


def _decimal(value) -> Decimal:
    return Decimal(str(value if value not in (None, "") else "0"))


def _distribute(values: list[Fraction], total) -> list[Decimal]:
    total_cents = int(_decimal(total) * 100)
    if not values or total_cents <= 0:
        return [ZERO for _ in values]
    cents = [int(value * 100) for value in values]
    remainders = [value * 100 - cent for value, cent in zip(values, cents)]
    order = sorted(range(len(values)), key=lambda index: remainders[index], reverse=True)
    difference = total_cents - sum(cents)
    step = 1 if difference > 0 else -1
    if step < 0:
        order.reverse()
    position = 0
    while difference:
        cents[order[position % len(order)]] += step
        difference -= step
        position += 1
    return [Decimal(cent) / 100 for cent in cents]


def _table_style(header=False, shaded_rows=None, total_rows=None):
    commands = [
        ("BOX", (0, 0), (-1, -1), 0.9, BORDER_COLOR),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]

    if header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), HEADER_FILL))

    if shaded_rows:
        for row in shaded_rows:
            commands.append(("BACKGROUND", (0, row), (-1, row), HEADER_FILL))

    if total_rows:
        for row in total_rows:
            commands.append(("BACKGROUND", (0, row), (-1, row), HEADER_FILL))
            commands.append(("LINEABOVE", (0, row), (-1, row), 0.9, BORDER_COLOR))

    return TableStyle(commands)


class _NumberedCanvas(Canvas):
    footer_font = FONT_REGULAR_NAME

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self.saveState()
            self.setFont(self.footer_font, FONT_SIZE_SMALL)
            self.setFillColor(BORDER_COLOR)
            self.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Strona {self._pageNumber} z {total}")
            self.restoreState()
            super().showPage()
        super().save()


def _stay_days(parts: list[dict], segments: list[dict]) -> list[dict]:
    days = []
    for index, part in enumerate(parts):
        segment = segments[index] if index < len(segments) else {}
        part_start, part_end = _local(part["start"]), _local(part["end"])
        input_days = segment.get("days") or []
        for position in range(len(part["days"])):
            start = part_start + timedelta(days=position)
            flags = input_days[position] if position < len(input_days) else {}
            days.append({
                "start": start,
                "end": min(start + timedelta(days=1), part_end),
                "stay": part["key"] == PART_TRIP or part["foreign"],
                "foreign": segment.get("type") == "foreign",
                "rate": _fraction(segment.get("rate")),
                "lodging_limit": _fraction(segment.get("lodging_limit")),
                "lodging_eligible": bool(flags.get("lodging_eligible")),
                "local_eligible": bool(flags.get("local_transport_eligible")),
            })
    return days


def _night_of(day: dict, trip_start, trip_end) -> date:
    current = trip_start.date()
    while current < trip_end.date():
        moment = timezone.make_aware(datetime.combine(current, time(23)), timezone.get_current_timezone())
        if day["start"] <= moment < day["end"]:
            return current
        current += timedelta(days=1)
    return day["start"].date()


def _transport_rows(form: dict, modes: dict) -> list[tuple[str, str]]:
    rows = [("Główny środek transportu", modes["transport_mode_label"])]
    if modes["transport_mode"] == TravelRequest.TRANSPORT_PRIVATE_CAR:
        if modes.get("vehicle_type_label"):
            rows.append(("Rodzaj pojazdu", modes["vehicle_type_label"]))
        if form.get("vehicle_registration"):
            rows.append(("Numer rejestracyjny", form["vehicle_registration"]))
        rows.append(("Stawka za 1 km", f"{_number(modes['km_rate'])} PLN"))
    return rows


def _local_mode_text(modes: dict, req: TravelRequest) -> str:
    mode = modes["local_transport_mode"]
    if mode == TravelRequest.LOCAL_FLAT:
        return "Ryczałt"
    if mode == TravelRequest.LOCAL_DOCUMENTED:
        return "Według biletów"
    if mode == TravelRequest.LOCAL_NONE:
        return "Brak dojazdów komunikacją miejską"
    return modes["local_transport_mode_label"]


def _lodging_mode_text(modes: dict, has_invoices: bool, has_flat: bool) -> str:
    mode = modes["lodging_mode"]
    if mode in (TravelRequest.LODGING_NONE, TravelRequest.LODGING_PROVIDED):
        return modes["lodging_mode_label"]
    if has_invoices and has_flat:
        return "Rachunki i ryczałt za noce bez rachunku"
    if has_flat:
        return "Ryczałt za noce bez rachunku"
    if has_invoices:
        return "Rachunki"
    return "Bez noclegu"


def render_settlement_pdf(req: TravelRequest, settlement: Settlement, system: SystemSettings) -> bytes:
    base = ParagraphStyle("base", fontName=FONT_REGULAR_NAME, fontSize=FONT_SIZE_BASE, leading=11)
    small = ParagraphStyle("small", parent=base, fontSize=FONT_SIZE_SMALL, leading=10)
    right = base
    strong = ParagraphStyle("strong", parent=base, fontName=FONT_BOLD_NAME)
    strong_right = strong
    total_label = ParagraphStyle("total_label", parent=strong, alignment=TA_RIGHT)

    number = req.number.replace("/", "-")

    def p(text, style=base):
        if text is None:
            text = "-"
        return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)

    def make_table(rows, widths, header=False, shaded_rows=None, total_rows=None, repeat_header=False, spans=()):
        repeat = 1 if repeat_header and header else 0
        table = Table(rows, colWidths=widths, repeatRows=repeat, hAlign="LEFT")
        table.setStyle(_table_style(header=header, shaded_rows=shaded_rows, total_rows=total_rows))
        for span in spans:
            start, end = (span[0], span[1]) if isinstance(span[0], tuple) else ((0, span[0]), (span[1], span[0]))
            table.setStyle(TableStyle([("SPAN", start, end)]))
        return table

    def section_title(text):
        return make_table([[p(text, strong)]], (PAGE_WIDTH,), shaded_rows=[0])

    def mode_row(label, text=None):
        rows = label if isinstance(label, list) else [(label, text)]
        return make_table([[p(name, strong), p(value)] for name, value in rows], (48 * mm, 126 * mm))

    def section(flowables):
        flowables = [flowable for flowable in flowables if flowable is not None]
        for flowable in flowables[:-1]:
            flowable.keepWithNext = True
        story.extend(flowables)
        story.append(Spacer(1, 8))

    result = settlement.result or {}
    totals = result.get("totals_pln") or {}
    form = settlement.form_data or {}
    calculation_input = settlement.calculation_input or {}
    segments = calculation_input.get("segments") or []
    modes = settlement_modes(req, form)
    rows = expense_rows(req, form, settlement.fx_snapshot)
    fx = {snapshot.get("category"): snapshot for snapshot in settlement.fx_snapshot or []}
    parts = diet_parts(req, form, result)
    if len(parts) != len(segments):
        parts = []
    days = _stay_days(parts, segments)
    trip_start, trip_end = _local(settlement.actual_start), _local(settlement.actual_end)
    story = []

    def document_money(item) -> dict:
        pln = item["amount_pln"] if item["amount_pln"] is not None else item["amount"]
        return {
            "amount": _money_text(item["amount"]),
            "currency": item["currency"],
            "rate": _number(item["rate"]) if item["rate"] else "",
            "pln": _decimal(pln),
        }

    def flat_money(value: Decimal) -> dict:
        return {"amount": _money_text(value), "currency": "PLN", "rate": "", "pln": value}

    def expense_table(columns, entries, total, empty_text=None):
        foreign = any(entry["money"] and entry["money"]["currency"] != "PLN" for entry in entries)
        money_headers = ["Kwota", "Waluta", "Kurs", "Kwota (PLN)"] if foreign else ["Kwota (PLN)"]
        money_widths = [20, 16, 15, 24] if foreign else [26]
        flexible = sum(1 for _, width in columns if width is None) or 1
        fill = (174 - sum(width or 0 for _, width in columns) - sum(money_widths)) / flexible
        widths = [(width or fill) * mm for _, width in columns] + [width * mm for width in money_widths]
        header = [p(text, strong) for text, _ in columns] + [
            p(text, strong_right) for text in money_headers
        ]
        table_rows = [header] if entries else []
        spans = []
        count = len(widths)
        if not entries and empty_text:
            spans.append((len(table_rows), -1))
            table_rows.append([p(empty_text)] + [""] * (count - 1))
        for entry in entries:
            row = [p(cell) for cell in entry["cells"]]
            if entry.get("merge"):
                first, last = entry["merge"]
                spans.append(((first, len(table_rows)), (last, len(table_rows))))
            money = entry["money"]
            if foreign:
                if money is None:
                    row += ["", "", "", p(_money_text(entry["pln"]), right)]
                else:
                    row += [
                        p(money["amount"], right), p(money["currency"]), p(money["rate"], right),
                        p(_money_text(money["pln"]), right),
                    ]
            else:
                row.append(p(_money_text(money["pln"] if money else entry["pln"]), right))
            table_rows.append(row)
        if not entries:
            return make_table(table_rows, widths, spans=spans) if table_rows else None
        total_row = len(table_rows)
        spans.append((total_row, -2))
        table_rows.append([p("Suma", total_label)] + [""] * (count - 2) + [p(_money_text(total), strong_right)])
        return make_table(table_rows, widths, header=True, total_rows=[total_row], repeat_header=True, spans=spans)

    stages = [stage for stage in form.get("stages") or [] if stage.get("city")]
    destinations = [(stage["city"], stage.get("country_name") or "Polska") for stage in stages] or [
        (req.destination_city, req.country_name if req.is_foreign and req.country_name else "Polska")
    ]

    def place_row(label, city, country):
        if req.is_foreign:
            return [p(label, strong), p(city), p("Państwo", strong), p(country)]
        return [p(label, strong), p(city), "", ""]

    header_rows = [
        [p("Numer delegacji", strong), "", "", p(number)],
        [p("Pracodawca", strong), p(system.company_name or "-"), "", ""],
        [p("Pracownik", strong), p(_name(req.owner)), "", ""],
        [p("Rodzaj podróży", strong), p(req.get_trip_type_display()), "", ""],
        place_row("Miejscowość wyjazdu", req.departure_city, "Polska"),
    ]
    first_destination = len(header_rows)
    for city, country in destinations:
        header_rows.append(place_row("Miejscowość docelowa", city, country))
    header_rows.append(place_row("Miejscowość powrotu", req.return_city, "Polska"))
    place_rows = range(first_destination - 1, len(header_rows))
    spans = [((0, 0), (2, 0))] + [
        ((1, row), (3, row)) for row in range(1, len(header_rows))
        if not (req.is_foreign and row in place_rows)
    ]
    if len(destinations) > 1:
        spans.append(((0, first_destination), (0, first_destination + len(destinations) - 1)))
        for row in range(first_destination + 1, first_destination + len(destinations)):
            header_rows[row][0] = ""
    header_table = make_table(header_rows, (38 * mm, 49 * mm, 38 * mm, 49 * mm), spans=spans)
    header_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    section([header_table])

    uses_private_car = modes["transport_mode"] == TravelRequest.TRANSPORT_PRIVATE_CAR
    has_invoices = any(row["group"] == "lodging" for row in rows)

    exceeds_limit = lodging_exceeds_limit(rows, calculation_input)
    consents = [
        ("Użycie pojazdu prywatnego (kilometrówka)", uses_private_car, req.private_vehicle_approved),
        ("Zwrot kosztów noclegu ponad limit", exceeds_limit, req.lodging_over_limit_approved),
        (
            "Zwrot biletów komunikacji miejskiej",
            modes["local_transport_mode"] == TravelRequest.LOCAL_DOCUMENTED,
            req.local_transport_documents_approved,
        ),
    ]
    consent_rows = [[p("Zgoda", strong), p("Status", strong)]]
    for label, applies, granted in consents:
        status = "Nie dotyczy" if not applies else "Udzielona" if granted else "Odrzucona"
        consent_rows.append([p(label), p(status)])
    consent_table = make_table(consent_rows, (138 * mm, 36 * mm), header=True)
    section([KeepTogether([consent_table])])

    if parts:
        with_currency = req.is_foreign
        if with_currency:
            column_names = (
                "Okres", "Doba", "Wymiar", "Stawka", "Waluta", "Kurs", "Zapewnione posiłki", "Należne", "Kwota (PLN)",
            )
            widths = tuple(width * mm for width in (33, 12, 15, 15, 15, 15, 28, 16, 25))
        else:
            column_names = ("Okres", "Doba", "Wymiar", "Stawka", "Zapewnione posiłki", "Należne", "Kwota")
            widths = tuple(width * mm for width in (34, 12, 16, 22, 46, 18, 26))
        numeric = {"Stawka", "Kurs", "Należne", "Kwota", "Kwota (PLN)"}
        count = len(column_names)

        part_days = []
        exact = {"domestic": [], "foreign": []}
        for part, segment in zip(parts, segments):
            foreign = segment.get("type") == "foreign"
            rate = _fraction(segment.get("rate"))
            input_days = segment.get("days") or []
            entries = []
            for position, day in enumerate(part["days"]):
                a_j = Fraction(str(day["a_j"]))
                input_day = input_days[position] if position < len(input_days) else {}
                meals = input_day.get("meals") or day["meals"]
                m_j = tuple(1 if meals.get(key) else 0 for key, _ in MEAL_LABELS)
                hospital = 1 if input_day.get("hospital") else 0
                if foreign:
                    share = foreign_diet(Fraction(1), [a_j], [m_j], [hospital])
                else:
                    share = domestic_diet(Fraction(1), [a_j], [m_j])
                entries.append({"day": day, "a_j": a_j, "meals": meals, "hospital": hospital, "share": share})
                exact["foreign" if foreign else "domestic"].append(rate * share)
            part_days.append(entries)
        amounts = {
            "domestic": iter(_distribute(exact["domestic"], totals.get("D_kr", totals.get("D")))),
            "foreign": iter(_distribute(exact["foreign"], totals.get("D_zag"))),
        }

        def money_cell(value, style=right):
            return p(_money_text(value) if with_currency else _pln(value), style)

        diet_rows = []
        shaded, total_rows, spans = [], [], []
        for index, (part, segment, entries) in enumerate(zip(parts, segments, part_days)):
            rate = _fraction(segment.get("rate"))
            foreign = segment.get("type") == "foreign"
            snapshot = fx.get(f"segments[{index}].rate") or {}
            if foreign:
                country = segment.get("country") or (part.get("label") or "").split("-")[-1].strip()
                heading = f"Część zagraniczna delegacji - {country}"
            else:
                heading = "Część krajowa delegacji"

            if req.is_foreign:
                shaded.append(len(diet_rows))
                spans.append((len(diet_rows), -1))
                diet_rows.append([p(heading, strong)] + [""] * (count - 1))
            shaded.append(len(diet_rows))
            diet_rows.append([p(name, strong_right if name in numeric else strong) for name in column_names])

            part_start, part_end = _local(part["start"]), _local(part["end"])
            part_total = Decimal("0")
            for position, entry in enumerate(entries):
                amount = next(amounts["foreign" if foreign else "domestic"])
                part_total += amount
                day_start = part_start + timedelta(days=position)
                day_end = min(day_start + timedelta(days=1), part_end)
                meals_text = (
                    "pobyt w szpitalu" if entry["hospital"]
                    else ", ".join(label for key, label in MEAL_LABELS if entry["meals"].get(key)) or "brak"
                )
                if with_currency:
                    if foreign and snapshot.get("currency"):
                        rate_cells = [
                            p(_money_text(snapshot.get("source_amount")), right),
                            p(snapshot["currency"]),
                            p(_number(snapshot.get("rate")), right),
                        ]
                    else:
                        rate_cells = [p(_money_text(rate), right), p("PLN"), p("-", right)]
                else:
                    rate_cells = [p(_pln(rate), right)]
                diet_rows.append(
                    [p(f"{_when(day_start)} -\n{_when(day_end)}"), p(entry["day"]["day"]), p(_percent(entry["a_j"]))]
                    + rate_cells
                    + [p(meals_text), p(_percent(entry["share"]), right), money_cell(amount)]
                )

            if len(parts) > 1:
                total_rows.append(len(diet_rows))
                spans.append((len(diet_rows), -2))
                diet_rows.append([p("Suma", total_label)] + [""] * (count - 2) + [money_cell(part_total, strong_right)])

        total_rows.append(len(diet_rows))
        spans.append((len(diet_rows), -2))
        diet_rows.append(
            [p("Suma diety" if len(parts) > 1 else "Suma", total_label)] + [""] * (count - 2)
            + [money_cell(totals.get("D"), strong_right)]
        )

        section([
            section_title(CATEGORY_LABELS["D"]),
            make_table(diet_rows, widths, shaded_rows=shaded, total_rows=total_rows, spans=spans),
        ])

    documented = {category: Decimal("0") for category in "PKNW"}
    accepted = {}
    for item in rows:
        value = item_amount(item, calculation_input)
        accepted[item["key"]] = value
        documented[{"tickets": "P", "local_transport": "K", "lodging": "N", "other": "W"}[item["group"]]] += value

    def rest_of(category: str) -> Decimal:
        return max(_decimal(totals.get(category)) - documented[category], ZERO)

    def flat_amounts(values: list[Fraction], category: str) -> list[Decimal]:
        return _distribute(values, rest_of(category))

    transport_entries = []
    if uses_private_car:
        legs = [leg for leg in form.get("distance_legs") or [] if _decimal(leg.get("km"))]
        km_rate = _decimal(modes["km_rate"])
        vehicle = modes.get("vehicle_type_label") or "Pojazd prywatny"
        if not legs:
            legs = [{"from": req.departure_city, "to": req.return_city,
                     "km": form.get("distance_km"), "date": None}]
        leg_amounts = flat_amounts([_fraction(leg.get("km")) * _fraction(km_rate) for leg in legs], "P")
        for leg, amount in zip(legs, leg_amounts):
            transport_entries.append({
                "cells": [
                    _day(leg["date"]) if leg.get("date") else "-", leg.get("from") or "-", leg.get("to") or "-",
                    vehicle, f"{_number(leg.get('km'))} km",
                ],
                "money": flat_money(amount),
            })
    tickets = form.get("tickets") or []
    for item in rows:
        if item["group"] != "tickets":
            continue
        position = item["key"].split(":")[1]
        ticket = tickets[int(position)] if position.isdigit() and int(position) < len(tickets) else {}
        extra = ["Transport publiczny", ""] if uses_private_car else ["Transport publiczny"]
        if ticket.get("from") or ticket.get("to"):
            cells, merge = [_day(item["expense_date"]), ticket.get("from") or "-", ticket.get("to") or "-"], None
        else:
            cells, merge = [_day(item["expense_date"]), item["description"] or "Bilet", ""], (1, 2)
        transport_entries.append({"cells": cells + extra, "money": document_money(item), "merge": merge})
    transport_columns = [("Data", 20), ("Skąd", None), ("Dokąd", None), ("Typ pojazdu", 34)]
    if uses_private_car:
        transport_columns.append(("Ilość km", 16))
    section([
        section_title(CATEGORY_LABELS["P"]),
        mode_row(_transport_rows(form, modes)),
        expense_table(transport_columns, transport_entries, totals.get("P")),
    ])

    def city_at(moment) -> str:
        for stage in stages:
            begin, finish = _local(stage.get("start")), _local(stage.get("end"))
            if begin and finish and begin <= moment < finish:
                return stage["city"]
        return "-"

    local_entries = []
    for item in rows:
        if item["group"] == "local_transport":
            local_entries.append({
                "cells": [_day(item["expense_date"]), item["description"] or "Bilet"],
                "money": document_money(item),
            })
    flat_days = []
    for day in days:
        if day["local_eligible"]:
            share = Fraction(1, 10) if day["foreign"] else Fraction(2, 10)
            flat_days.append({
                "start": day["start"].date(),
                "city": city_at(day["start"] + (day["end"] - day["start"]) / 2),
                "text": f"Ryczałt ({_percent(share)} diety)",
                "exact": day["rate"] * share,
                "count": 1,
            })
    transfers_rows = []
    for segment in segments:
        transfers = int(segment.get("terminal_transfers") or 0)
        if transfers:
            transfers_rows.append({
                "start": None,
                "city": "-",
                "text": "Dojazd z/do dworca lub lotniska",
                "exact": _fraction(segment.get("rate")) * transfers / 2,
                "count": transfers,
            })
    flats = flat_days + transfers_rows
    for entry, amount in zip(flats, flat_amounts([entry["exact"] for entry in flats], "K")):
        entry["amount"] = amount
    local_groups = []
    for entry in flat_days:
        last = local_groups[-1] if local_groups else None
        if last and last["city"] == entry["city"] and last["text"] == entry["text"] \
                and last["end"] + timedelta(days=1) == entry["start"]:
            last["end"] = entry["start"]
            last["count"] += 1
            last["amount"] += entry["amount"]
        else:
            local_groups.append({**entry, "end": entry["start"]})
    local_groups += [{**entry, "end": None} for entry in transfers_rows]

    if local_entries:
        for group in local_groups:
            local_entries.append({"cells": ["-", group["text"]], "money": flat_money(group["amount"])})
        local_columns = [("Data", 22), ("Opis", None)]
    else:
        for group in local_groups:
            if group["start"]:
                quantity = f"{group['count']} " + ("dzień" if group["count"] == 1 else "dni")
                period = [_day(group["start"]), _day(group["end"])]
            else:
                quantity = f"{group['count']} " + ("dojazd" if group["count"] == 1 else "dojazdy" if group["count"] < 5 else "dojazdów")
                period = ["-", "-"]
            local_entries.append({
                "cells": [group["text"], group["city"]] + period + [quantity],
                "money": flat_money(group["amount"]),
            })
        local_columns = [("Opis", None), ("Miasto", 26), ("Od", 20), ("Do", 20), ("Ilość", 18)]
    section([
        section_title(CATEGORY_LABELS["K"]),
        mode_row(
            "Sposób rozliczenia",
            "Ryczałt za dojazd z/do dworca lub lotniska"
            if modes["local_transport_mode"] == TravelRequest.LOCAL_NONE and local_entries
            else _local_mode_text(modes, req),
        ),
        expense_table(local_columns, local_entries, totals.get("K")),
    ])

    def city_of_night(night: date) -> str:
        return city_at(timezone.make_aware(datetime.combine(night, time(23)), timezone.get_current_timezone()))

    lodging_entries = []
    lodging_form = form.get("lodging") or []
    for item in rows:
        if item["group"] != "lodging":
            continue
        position = item["key"].split(":")[1]
        source = lodging_form[int(position)] if position.isdigit() and int(position) < len(lodging_form) else {}
        nights = int(item["nights"] or 1)
        money = document_money(item)
        lodging_entries.append({
            "cells": [
                source.get("hotel") or item["description"] or "-",
                city_of_night(date.fromisoformat(item["check_in"])) if item.get("check_in") else source.get("city") or "-",
                _day(item["check_in"]) if item.get("check_in") else "-",
                _day(item["check_out"]) if item.get("check_out") else _day(item["expense_date"]),
                str(nights),
            ],
            "money": money,
        })
        reduction = accepted[item["key"]] - money["pln"]
        if reduction < 0:
            segment = segments[item["segment"]] if item["segment"] is not None and item["segment"] < len(segments) else {}
            limit = _fraction(segment.get("lodging_limit")) if segment.get("type") == "foreign" else 20 * _fraction(segment.get("rate"))
            lodging_entries.append({
                "cells": [
                    f"Obniżenie do limitu: {nights} × {_pln(round_fraction(limit))} (brak zgody na zwrot ponad limit)",
                    "", "", "", "",
                ],
                "money": None,
                "pln": reduction,
            })
    flat_nights = []
    for day in days:
        if day["lodging_eligible"] and trip_start and trip_end:
            night = _night_of(day, trip_start, trip_end)
            if day["foreign"]:
                amount, text = day["lodging_limit"] / 4, "Ryczałt (25% limitu kosztów noclegu)"
            else:
                amount, text = day["rate"] * Fraction(3, 2), "Ryczałt (150% diety)"
            flat_nights.append({"night": night, "city": city_of_night(night), "text": text, "exact": amount})
    for entry, amount in zip(flat_nights, flat_amounts([entry["exact"] for entry in flat_nights], "N")):
        entry["amount"] = amount
    groups = []
    for entry in flat_nights:
        last = groups[-1] if groups else None
        if last and last["city"] == entry["city"] and last["text"] == entry["text"] and last["end"] == entry["night"]:
            last["end"] = entry["night"] + timedelta(days=1)
            last["nights"] += 1
            last["amount"] += entry["amount"]
        else:
            groups.append({**entry, "start": entry["night"], "end": entry["night"] + timedelta(days=1), "nights": 1})
    for group in groups:
        lodging_entries.append({
            "cells": [group["text"], group["city"], _day(group["start"]), _day(group["end"]), str(group["nights"])],
            "money": flat_money(group["amount"]),
        })
    section([
        section_title(CATEGORY_LABELS["N"]),
        mode_row(
            "Sposób rozliczenia",
            _lodging_mode_text(modes, has_invoices, any(day["lodging_eligible"] for day in days)),
        ),
        expense_table(
            [("Opis", None), ("Miasto", 26), ("Od", 20), ("Do", 20), ("Noce", 12)],
            lodging_entries, totals.get("N"),
        ),
    ])

    other_entries = [
        {"cells": [_day(item["expense_date"]), item["description"] or "-"], "money": document_money(item)}
        for item in rows if item["group"] == "other"
    ]
    section([
        section_title(CATEGORY_LABELS["W"]),
        expense_table([("Data", 22), ("Opis", None)], other_entries, totals.get("W"), "Brak innych wydatków"),
    ])

    summary_rows = []
    for category in "DPKNW":
        summary_rows.append([p(CATEGORY_LABELS[category]), p(_pln(totals.get(category)), right)])
    summary_rows.append([p("Suma kosztów podróży", strong), p(_pln(totals.get("C")), strong_right)])
    summary_rows.append([p("Pobrana zaliczka"), p(_pln(totals.get("Z")), right)])

    balance = _decimal(totals.get("R"))
    if balance > 0:
        balance_label = "Do wypłaty pracownikowi"
    elif balance < 0:
        balance_label = "Do zwrotu przez pracownika"
    else:
        balance_label = "Rozliczono bez dopłat"
    summary_rows.append([p(balance_label, strong), p(_pln(abs(balance)), strong_right)])

    section([KeepTogether([
        section_title("Zestawienie należności"),
        make_table(summary_rows, (138 * mm, 36 * mm), total_rows=[len(summary_rows) - 3, len(summary_rows) - 1]),
    ])])

    allocation = compute_allocation(req, settlement)
    if allocation and allocation.get("budgets"):
        columns = ("D", "P", "K", "N", "W", "C")
        budget_rows = [[p("Budżet", strong)] + [
            p(CATEGORY_LABELS.get(column, "Suma"), strong_right) for column in columns
        ]]
        for entry in allocation["budgets"]:
            budget = entry["budget"]
            details = [budget.get("kind_label") or ""]
            if budget.get("client_name"):
                details.append(budget["client_name"])
            budget_rows.append(
                [Paragraph(
                    f"{escape(budget['name'])}<br/><font size={FONT_SIZE_SMALL}>{escape(', '.join(filter(None, details)))}</font>",
                    base,
                )]
                + [p(_money_text(entry["amounts"].get(column)), right) for column in columns]
            )
        budget_rows.append([p("Suma", total_label)] + [
            p(_money_text(allocation["totals"].get(column)), strong_right) for column in columns
        ])
        section([KeepTogether([
            section_title("Podział kosztów na budżety (PLN)"),
            make_table(
                budget_rows, (44 * mm, 20 * mm, 22 * mm, 30 * mm, 20 * mm, 18 * mm, 20 * mm),
                header=True, total_rows=[len(budget_rows) - 1],
            ),
        ])])

    approval_rows = [
        ("Wniosek złożono", _when(req.submitted_at)),
        ("Wniosek zatwierdził(a)", f"{_name(req.reviewed_by)}, {_when(req.reviewed_at)}"),
        ("Rozliczenie złożono", _when(settlement.submitted_at)),
        ("Rozliczenie zatwierdził(a)", f"{_name(settlement.reviewed_by)}, {_when(settlement.reviewed_at)}"),
    ]

    signatures = Table(
        [
            [p("Pracownik", strong), p("Osoba zatwierdzająca", strong)],
            [p("data i podpis", small), p("data i podpis", small)],
        ],
        colWidths=(87 * mm, 87 * mm),
        rowHeights=[None, 22 * mm],
        hAlign="LEFT",
    )
    signatures.setStyle(_table_style(header=True))
    signatures.setStyle(TableStyle([("VALIGN", (0, 1), (-1, 1), "BOTTOM")]))

    story.append(KeepTogether([
        section_title("Zatwierdzenia"),
        make_table([[p(label, strong), p(value)] for label, value in approval_rows], (48 * mm, 126 * mm)),
        Spacer(1, 8),
        signatures,
    ]))

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=number,
        author=system.company_name or "System wspomagania podróży służbowych",
    )
    document.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue()
