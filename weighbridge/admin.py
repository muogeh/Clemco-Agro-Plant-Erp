from django.contrib import admin

from .models import WeighbridgeTicket


@admin.register(WeighbridgeTicket)
class WeighbridgeTicketAdmin(admin.ModelAdmin):
    list_display = (
        "ticket_number",
        "vehicle_registration",
        "driver_name",
        "gross_weight",
        "tare_weight",
        "net_weight",
        "recorded_by",
        "recorded_at",
    )
    search_fields = ("ticket_number", "vehicle_registration", "driver_name")
    list_filter = ("recorded_at",)
    readonly_fields = ("net_weight", "recorded_by", "recorded_at")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.recorded_by = request.user

        obj.full_clean()
        super().save_model(request, obj, form, change)