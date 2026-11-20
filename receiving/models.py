from django.db import models
from django.core.exceptions import ValidationError
from core.models import Warehouse
from weighbridge.models import WeighbridgeTicket


class GoodsReceipt(models.Model):

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        CONFIRMED = "CONFIRMED", "Confirmed"

    weighbridge_ticket = models.OneToOneField(
        WeighbridgeTicket,
        on_delete=models.PROTECT,
        related_name="goods_receipt",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    storage_location = models.CharField(max_length=150)
    received_quantity = models.DecimalField(
        max_digits=18, decimal_places=3
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    received_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    received_at = models.DateTimeField(auto_now_add=True)
    remarks = models.TextField(blank=True)

    def clean(self):
        # A missing ticket or an invalid quantity is reported by the form field itself.
        if not self.weighbridge_ticket_id or self.received_quantity is None:
            return

        ticket = self.weighbridge_ticket

        if self.received_quantity <= 0:
            raise ValidationError("Received quantity must be greater than zero.")

        if self.received_quantity > ticket.net_weight:
            raise ValidationError("Received quantity cannot exceed net weight.")

        if self.warehouse_id:
            company_id = ticket.inspection.purchase_order_line.purchase_order.company_id

            if self.warehouse.site.company_id != company_id:
                raise ValidationError("Warehouse belongs to another company.")

    def __str__(self):
        return f"Goods receipt - {self.weighbridge_ticket.ticket_number}"