from django import forms

from .models import GoodsReceipt
from weighbridge.models import WeighbridgeTicket
from core.models import Warehouse


class GoodsReceiptForm(forms.ModelForm):

    class Meta:
        model = GoodsReceipt

        fields = [
            "weighbridge_ticket",
            "warehouse",
            "storage_location",
            "received_quantity",
            "remarks",
        ]

        widgets = {
            "storage_location": forms.TextInput(
                attrs={
                    "placeholder": "e.g. Warehouse A, Section 2"
                }
            ),
            "received_quantity": forms.NumberInput(
                attrs={
                    "step": "0.001",
                    "min": "0.001",
                }
            ),
            "remarks": forms.Textarea(
                attrs={"rows": 3}
            ),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["weighbridge_ticket"].queryset = (
            WeighbridgeTicket.objects
            .filter(
                inspection__decision__in=["ACCEPTED", "PARTIAL"],
                inspection__purchase_order_line__purchase_order__company=company,
                goods_receipt__isnull=True,
            )
            .select_related(
                "inspection__purchase_order_line__product",
                "inspection__purchase_order_line__purchase_order",
            )
            .order_by("-recorded_at")
        )

        self.fields["warehouse"].queryset = (
            Warehouse.objects
            .filter(
                site__company=company,
                site__is_active=True,
                is_active=True,
            )
            .select_related("site")
            .order_by("site__name", "name")
        )

    def clean(self):
        cleaned_data = super().clean()

        ticket = cleaned_data.get("weighbridge_ticket")
        warehouse = cleaned_data.get("warehouse")
        quantity = cleaned_data.get("received_quantity")
        storage_location = cleaned_data.get("storage_location")

        if ticket:
            if ticket.inspection.decision not in ("ACCEPTED", "PARTIAL"):
                self.add_error(
                    "weighbridge_ticket",
                    "This material has not been approved by Quality Control.",
                )

            if hasattr(ticket, "goods_receipt"):
                self.add_error(
                    "weighbridge_ticket",
                    "A goods receipt already exists for this ticket.",
                )

        if quantity is not None and quantity <= 0:
            self.add_error(
                "received_quantity",
                "Received quantity must be greater than zero.",
            )

        if storage_location is not None and not storage_location.strip():
            self.add_error(
                "storage_location",
                "Enter the storage location.",
            )

        if ticket and warehouse:
            order = (
                ticket.inspection
                .purchase_order_line
                .purchase_order
            )

            if warehouse.site.company_id != order.company_id:
                self.add_error(
                    "warehouse",
                    "This warehouse belongs to another company.",
                )

            if warehouse.site_id != order.site_id:
                self.add_error(
                    "warehouse",
                    "Select a warehouse at the purchase order delivery site.",
                )

        return cleaned_data
