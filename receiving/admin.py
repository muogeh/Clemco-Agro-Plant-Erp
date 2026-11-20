from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from .models import GoodsReceipt
from .services import confirm_goods_receipt


@admin.action(description="Confirm selected goods receipts and update inventory")
def confirm_selected_receipts(modeladmin, request, queryset):
    successful = 0
    failed = 0

    for receipt in queryset:
        try:
            confirm_goods_receipt(receipt.pk, request.user)
            successful += 1

        except ValidationError as error:
            failed += 1
            modeladmin.message_user(
                request,
                f"Receipt {receipt.pk}: {'; '.join(error.messages)}",
                level=messages.ERROR,
            )

    if successful:
        modeladmin.message_user(
            request,
            f"{successful} receipt(s) confirmed. Inventory updated.",
            level=messages.SUCCESS,
        )

    if failed:
        modeladmin.message_user(
            request,
            f"{failed} receipt(s) could not be confirmed.",
            level=messages.WARNING,
        )


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "weighbridge_ticket",
        "warehouse",
        "storage_location",
        "received_quantity",
        "status",
        "received_by",
        "received_at",
    )
    search_fields = (
        "weighbridge_ticket__ticket_number",
        "storage_location",
    )
    list_filter = ("status", "warehouse")
    readonly_fields = ("status", "received_by", "received_at")
    actions = [confirm_selected_receipts]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.received_by = request.user
        super().save_model(request, obj, form, change)