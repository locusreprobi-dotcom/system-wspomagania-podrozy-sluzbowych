from django.contrib import admin

from .models import Budget, Settlement, SystemSettings, TravelRequest


@admin.register(TravelRequest)
class TravelRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "owner", "destination_city", "trip_type", "status", "planned_start", "planned_end")
    list_filter = ("status", "trip_type")
    search_fields = ("destination_city", "purpose", "owner__username", "owner__last_name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "client_name", "client_location", "is_active")
    list_filter = ("kind", "is_active")
    search_fields = ("name", "client_name", "client_location")


@admin.register(Settlement)
class SettlementAdmin(admin.ModelAdmin):
    list_display = ("id", "request", "status", "submitted_at", "reviewed_at")
    list_filter = ("status",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not SystemSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
