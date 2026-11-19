from django import forms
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