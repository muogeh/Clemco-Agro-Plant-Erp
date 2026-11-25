from django import forms
from django.core.exceptions import ValidationError
from django.forms import BaseInlineFormSet, inlineformset_factory

from core.models import Site
from inventory.models import Product

from .models import PurchaseOrder, PurchaseOrderLine, Supplier


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = [
            "name",
            "contact_person",
            "phone",
            "email",
            "address",
            "is_active",
        ]
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.company = company

    def clean_name(self):
        name = self.cleaned_data["name"].strip()

        if not name:
            raise ValidationError("Enter the supplier name.")

        duplicates = Supplier.objects.filter(company=self.company, name__iexact=name)

        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)

        if duplicates.exists():
            raise ValidationError("A supplier with this name already exists.")

        return name


class PurchaseOrderForm(forms.ModelForm):
    class Meta:
        model = PurchaseOrder
        fields = [
            "supplier",
            "site",
            "order_date",
            "expected_delivery_date",
            "notes",
        ]
        widgets = {
            "order_date": forms.DateInput(attrs={"type": "date"}),
            "expected_delivery_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["supplier"].queryset = (
            Supplier.objects.filter(company=company, is_active=True).order_by("name")
        )
        self.fields["site"].queryset = (
            Site.objects.filter(company=company, is_active=True).order_by("name")
        )
        self.fields["site"].label = "Delivery site"

    def clean(self):
        cleaned_data = super().clean()

        order_date = cleaned_data.get("order_date")
        expected = cleaned_data.get("expected_delivery_date")

        if order_date and expected and expected < order_date:
            self.add_error(
                "expected_delivery_date",
                "The delivery date cannot be before the order date.",
            )

        return cleaned_data


class PurchaseOrderLineForm(forms.ModelForm):
    class Meta:
        model = PurchaseOrderLine
        fields = ["product", "quantity", "unit_price"]

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["product"].queryset = (
            Product.objects.filter(company=company, is_active=True).order_by("name")
        )
        self.fields["product"].label_from_instance = (
            lambda product: f"{product.name} ({product.unit})"
        )


class BasePurchaseOrderLineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()

        if any(self.errors):
            return

        lines = [
            form.cleaned_data
            for form in self.forms
            if form.cleaned_data and not form.cleaned_data.get("DELETE", False)
        ]

        if not lines:
            raise ValidationError("Add at least one product line.")

        products = [line["product"].pk for line in lines]

        if len(products) != len(set(products)):
            raise ValidationError("Each product can appear only once on an order.")


PurchaseOrderLineFormSet = inlineformset_factory(
    PurchaseOrder,
    PurchaseOrderLine,
    form=PurchaseOrderLineForm,
    formset=BasePurchaseOrderLineFormSet,
    extra=3,
    can_delete=True,
)
