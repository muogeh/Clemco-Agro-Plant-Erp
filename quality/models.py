from django.db import models
from django.core.exceptions import ValidationError
from procurement.models import PurchaseOrderLine


class QualityInspection(models.Model):

    class Decision(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        PARTIAL = "PARTIAL", "Partially Accepted"

    purchase_order_line = models.ForeignKey(
        PurchaseOrderLine,
        on_delete=models.PROTECT,
        related_name="inspections",
    )
    inspection_number = models.CharField(max_length=40, unique=True)
    sample_reference = models.CharField(max_length=100, blank=True)
    moisture_percentage = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    impurity_percentage = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    damaged_material_percentage = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    decision = models.CharField(
        max_length=10,
        choices=Decision.choices,
        default=Decision.PENDING,
    )
    accepted_quantity = models.DecimalField(
        max_digits=18, decimal_places=3, default=0
    )
    rejected_quantity = models.DecimalField(
        max_digits=18, decimal_places=3, default=0
    )
    remarks = models.TextField(blank=True)
    inspected_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        related_name="quality_inspections",
    )
    inspected_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        if self.accepted_quantity < 0 or self.rejected_quantity < 0:
            raise ValidationError("Inspection quantities cannot be negative.")

        if (
            self.purchase_order_line_id
            and self.accepted_quantity + self.rejected_quantity
            > self.purchase_order_line.quantity
        ):
            raise ValidationError("Inspection quantities exceed the ordered quantity.")

        if self.decision == self.Decision.ACCEPTED and self.rejected_quantity:
            raise ValidationError("A fully accepted inspection cannot have rejected quantity.")

        if self.decision == self.Decision.REJECTED and self.accepted_quantity:
            raise ValidationError("A rejected inspection cannot have accepted quantity.")

        if self.decision == self.Decision.PARTIAL:
            if not self.accepted_quantity or not self.rejected_quantity:
                raise ValidationError("Partial acceptance requires accepted and rejected quantities.")

    def __str__(self):
        return self.inspection_number