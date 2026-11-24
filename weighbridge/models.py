from django.db import models
from django.core.exceptions import ValidationError
from django.db.models import F
from quality.models import QualityInspection


class WeighbridgeTicket(models.Model):

    inspection = models.OneToOneField(
        QualityInspection,
        on_delete=models.PROTECT,
        related_name="weighbridge_ticket",
    )
    ticket_number = models.CharField(max_length=40, unique=True)
    vehicle_registration = models.CharField(max_length=30)
    driver_name = models.CharField(max_length=150)
    gross_weight = models.DecimalField(max_digits=18, decimal_places=3)
    tare_weight = models.DecimalField(max_digits=18, decimal_places=3)
    net_weight = models.DecimalField(max_digits=18, decimal_places=3, editable=False)
    recorded_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        related_name="weighbridge_tickets",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)
    remarks = models.TextField(blank=True)

    def clean(self):
        if self.inspection_id:
            if self.inspection.decision not in [
                QualityInspection.Decision.ACCEPTED,
                QualityInspection.Decision.PARTIAL,
            ]:
                raise ValidationError(
                    "QC must accept the material before weighbridge recording."
                )

        # Missing or invalid weights are reported by the form fields themselves.
        if self.gross_weight is None or self.tare_weight is None:
            return

        if self.gross_weight <= 0:
            raise ValidationError("Gross weight must be greater than zero.")

        if self.tare_weight < 0:
            raise ValidationError("Tare weight cannot be negative.")

        if self.tare_weight >= self.gross_weight:
            raise ValidationError("Tare weight must be less than gross weight.")

    def save(self, *args, **kwargs):
        self.net_weight = self.gross_weight - self.tare_weight
        super().save(*args, **kwargs)

    def __str__(self):
        return self.ticket_number