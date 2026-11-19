from django.contrib import admin

from .models import QualityInspection


@admin.register(QualityInspection)
class QualityInspectionAdmin(admin.ModelAdmin):
    list_display = (
        "inspection_number",
        "purchase_order_line",
        "decision",
        "accepted_quantity",
        "rejected_quantity",
        "inspected_by",
        "inspected_at",
    )
    search_fields = (
        "inspection_number",
        "sample_reference",
        "purchase_order_line__purchase_order__order_number",
    )
    list_filter = ("decision", "inspected_at")
    readonly_fields = ("inspected_by", "inspected_at")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.inspected_by = request.user
        super().save_model(request, obj, form, change)