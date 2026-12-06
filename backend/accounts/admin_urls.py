from django.urls import path

from . import admin_views

urlpatterns = [
    path("", admin_views.users, name="admin-users"),
    path("<int:pk>/", admin_views.user_detail, name="admin-user-detail"),
    path("<int:pk>/password/", admin_views.user_password, name="admin-user-password"),
]
