from django import forms
from django.db.models import Q

from procurement.models import PurchaseOrderLine

from .models import QualityInspection


class QualityInspectionForm(forms.ModelForm):
    class Meta:
        model = QualityInspection
        fields = [
            "purchase_order_line",
            "inspection_number",
            "sample_reference",
            "moisture_percentage",
            "impurity_percentage",
            "damaged_material_percentage",
            "decision",
            "accepted_quantity",
            "rejected_quantity",
            "remarks",
        ]
        widgets = {
            "remarks": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Only lines of this company's approved or partly received orders.
        lines = Q(
            purchase_order__company=company,
            purchase_order__status__in=["APPROVED", "PARTIAL"],
        )

        # When editing, keep the inspection's own line available.
        if self.instance.pk:
            lines |= Q(pk=self.instance.purchase_order_line_id)

        queryset = (
            PurchaseOrderLine.objects
            .filter(lines, purchase_order__company=company)
            .select_related("purchase_order", "product")
            .order_by("-purchase_order__order_date", "purchase_order__order_number")
        )

        self.fields["purchase_order_line"].queryset = queryset
        self.fields["purchase_order_line"].label_from_instance = (
            lambda line: (
                f"{line.purchase_order.order_number} - "
                f"{line.product.name} "
                f"({line.quantity} {line.product.unit})"
            )
        )

    def clean(self):
        cleaned_data = super().clean()

        decision = cleaned_data.get("decision")
        accepted = cleaned_data.get("accepted_quantity")
        rejected = cleaned_data.get("rejected_quantity")

        if decision == "ACCEPTED":
            if not accepted or accepted <= 0:
                self.add_error(
                    "accepted_quantity",
                    "Enter a quantity greater than zero for accepted material.",
                )

        elif decision == "REJECTED":
            if not rejected or rejected <= 0:
                self.add_error(
                    "rejected_quantity",
                    "Enter a quantity greater than zero for rejected material.",
                )

        elif decision == "PARTIAL":
            if not accepted or accepted <= 0:
                self.add_error(
                    "accepted_quantity",
                    "Enter the accepted quantity.",
                )

            if not rejected or rejected <= 0:
                self.add_error(
                    "rejected_quantity",
                    "Enter the rejected quantity.",
                )

        return cleaned_data
