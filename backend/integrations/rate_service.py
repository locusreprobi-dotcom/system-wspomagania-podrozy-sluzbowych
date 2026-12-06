from datetime import date, datetime

from . import nbp
from .models import NbpRate


def get_rate_for_expense(currency_code: str, expense_date: date) -> dict:
    if isinstance(expense_date, datetime) or not isinstance(expense_date, date):
        raise TypeError("expense_date musi być obiektem datetime.date.")

    code = nbp.normalize_currency_code(currency_code)
    if code == "PLN":
        return nbp.pln_rate()

    cached = NbpRate.objects.filter(
        currency=code,
        expense_date=expense_date,
    ).first()
    if cached:
        return {
            "currency": cached.currency,
            "rate": cached.rate,
            "rate_date": cached.effective_date,
            "table_number": cached.table_number,
            "table": cached.table,
        }

    rate = nbp.get_rate_for_date(code, expense_date)
    NbpRate.objects.update_or_create(
        currency=code,
        expense_date=expense_date,
        defaults={
            "effective_date": rate["rate_date"],
            "table": rate["table"],
            "table_number": rate["table_number"],
            "rate": rate["rate"],
        },
    )
    return rate
