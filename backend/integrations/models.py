from django.db import models


class NbpRate(models.Model):
    currency = models.CharField(max_length=3)
    expense_date = models.DateField()
    effective_date = models.DateField()
    table = models.CharField(max_length=1)
    table_number = models.CharField(max_length=32)
    rate = models.DecimalField(max_digits=14, decimal_places=6)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["currency", "expense_date"],
                name="unique_nbp_currency_expense_date",
            )
        ]

    def __str__(self):
        return f"{self.currency} {self.expense_date}: {self.rate}"


class CountryAllowance(models.Model):
    country_name = models.CharField(max_length=100, unique=True)
    currency = models.CharField(max_length=3)
    daily_allowance = models.DecimalField(max_digits=12, decimal_places=2)
    lodging_limit = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["country_name"]
        verbose_name = "stawka diety zagranicznej"
        verbose_name_plural = "stawki diet zagranicznych"

    def __str__(self):
        return f"{self.country_name} ({self.currency})"
