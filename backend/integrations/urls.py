from django.urls import path

from . import views


urlpatterns = [
    path("currencies/", views.currencies, name="currencies"),
    path("country-allowances/", views.country_allowances, name="country-allowances"),
    path(
        "country-allowances/<int:pk>/",
        views.country_allowance_detail,
        name="country-allowance-detail",
    ),
]
