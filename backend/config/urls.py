from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/admin/users/", include("accounts.admin_urls")),
    path("api/", include("integrations.urls")),
    path("api/", include("delegations.urls")),
]
