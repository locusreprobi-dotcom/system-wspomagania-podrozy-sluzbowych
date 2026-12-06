from django.urls import path

from . import views

urlpatterns = [
    path("reference/", views.reference, name="reference"),
    path("settings/", views.system_settings, name="system-settings"),
    path("budgets/", views.budgets_list, name="budgets"),
    path("budgets/<int:pk>/", views.budget_detail, name="budget-detail"),
    path("requests/", views.requests_list, name="requests"),
    path("requests/estimate/", views.request_estimate, name="request-estimate"),
    path("requests/<int:pk>/", views.request_detail, name="request-detail"),
    path("requests/<int:pk>/submit/", views.request_submit, name="request-submit"),
    path("requests/<int:pk>/withdraw/", views.request_withdraw, name="request-withdraw"),
    path("requests/<int:pk>/cancel/", views.request_cancel, name="request-cancel"),
    path("requests/<int:pk>/settlement/", views.settlement_form, name="settlement-form"),
    path("requests/<int:pk>/settlement/preview/", views.settlement_preview, name="settlement-preview"),
    path("requests/<int:pk>/settlement/submit/", views.settlement_submit, name="settlement-submit"),
    path("requests/<int:pk>/settlement/pdf/", views.settlement_pdf, name="settlement-pdf"),
    path("admin/requests/", views.admin_requests, name="admin-requests"),
    path("admin/requests/<int:pk>/decision/", views.admin_request_decision, name="admin-request-decision"),
    path("admin/settlements/", views.admin_settlements, name="admin-settlements"),
    path(
        "admin/settlements/<int:pk>/budgets/",
        views.admin_settlement_budgets,
        name="admin-settlement-budgets",
    ),
    path(
        "admin/settlements/<int:pk>/allocation/",
        views.admin_settlement_allocation,
        name="admin-settlement-allocation",
    ),
    path(
        "admin/settlements/<int:pk>/consents/",
        views.admin_settlement_consents,
        name="admin-settlement-consents",
    ),
    path(
        "admin/settlements/<int:pk>/decision/",
        views.admin_settlement_decision,
        name="admin-settlement-decision",
    ),
]
