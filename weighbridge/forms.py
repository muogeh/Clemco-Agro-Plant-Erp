from django import forms

from quality.models import QualityInspection

from .models import WeighbridgeTicket


class WeighbridgeTicketForm(forms.ModelForm):
    class Meta:
        model = WeighbridgeTicket
        fields = [
            "inspection",
            "ticket_number",
            "vehicle_registration",
            "driver_name",
            "gross_weight",
            "tare_weight",
            "remarks",
        ]
        widgets = {
            "remarks": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Only material that Quality Control has approved, from this
        # company's orders, and that has not been weighed yet.
        self.fields["inspection"].queryset = (
            QualityInspection.objects
            .filter(
                decision__in=["ACCEPTED", "PARTIAL"],
                purchase_order_line__purchase_order__company=company,
                weighbridge_ticket__isnull=True,
            )
            .select_related(
                "purchase_order_line__purchase_order",
                "purchase_order_line__product",
            )
            .order_by("-id")
        )

        self.fields["inspection"].label_from_instance = (
            lambda inspection: (
                f"{inspection.inspection_number} - "
                f"{inspection.purchase_order_line.purchase_order.order_number} - "
                f"{inspection.purchase_order_line.product.name} "
                f"(accepted {inspection.accepted_quantity})"
            )
        )

    def clean(self):
        cleaned_data = super().clean()

        inspection = cleaned_data.get("inspection")
        gross = cleaned_data.get("gross_weight")
        tare = cleaned_data.get("tare_weight")

        if inspection and inspection.decision not in ("ACCEPTED", "PARTIAL"):
            self.add_error(
                "inspection",
                "Only QC-approved material can proceed to the weighbridge.",
            )

        if gross is not None and tare is not None:
            if gross <= 0:
                self.add_error("gross_weight", "Gross weight must be greater than zero.")

            if tare < 0:
                self.add_error("tare_weight", "Tare weight cannot be negative.")

            if tare >= gross:
                self.add_error(
                    "tare_weight",
                    "Tare weight must be less than gross weight.",
                )

        return cleaned_data
