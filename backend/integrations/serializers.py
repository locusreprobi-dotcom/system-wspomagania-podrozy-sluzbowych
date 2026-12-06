from .models import CountryAllowance


def serialize_allowance(row: CountryAllowance) -> dict:
    return {
        "id": row.id,
        "country_name": row.country_name,
        "currency": row.currency,
        "daily_allowance": str(row.daily_allowance),
        "lodging_limit": str(row.lodging_limit),
        "is_active": row.is_active,
    }
