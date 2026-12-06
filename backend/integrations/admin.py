from django.contrib import admin

from .models import CountryAllowance, NbpRate


@admin.register(CountryAllowance)
class CountryAllowanceAdmin(admin.ModelAdmin):
    list_display = (
        "country_name",
        "currency",
        "daily_allowance",
        "lodging_limit",
        "is_active",
        "updated_at",
    )
    list_filter = ("is_active", "currency")
    search_fields = ("country_name", "currency")


@admin.register(NbpRate)
class NbpRateAdmin(admin.ModelAdmin):
    list_display = (
        "currency",
        "expense_date",
        "effective_date",
        "table",
        "table_number",
        "rate",
    )
    list_filter = ("currency", "table")
    search_fields = ("currency", "table_number")
