from django import forms

from core.models import Warehouse
from .models import ProductCategory, Product


class ProductCategoryForm(forms.ModelForm):
    class Meta:
        model = ProductCategory
        fields = ["name", "code", "description", "is_active"]


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "category",
            "code",
            "name",
            "description",
            "unit",
            "reorder_level",
            "is_active",
        ]

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.company = company

        if company:
            self.fields["category"].queryset = ProductCategory.objects.filter(
                company=company,
                is_active=True,
            )

    def save(self, commit=True):
        product = super().save(commit=False)
        product.company = self.company

        if commit:
            product.full_clean()
            product.save()

        return product


class StockReceiptForm(forms.Form):
    product = forms.ModelChoiceField(queryset=Product.objects.none())
    warehouse = forms.ModelChoiceField(queryset=Warehouse.objects.none())
    quantity = forms.DecimalField(min_value=0.001, max_digits=18, decimal_places=3)
    unit_cost = forms.DecimalField(min_value=0, max_digits=18, decimal_places=2)
    reference_number = forms.CharField(max_length=60)
    description = forms.CharField(required=False, widget=forms.Textarea)

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        if company:
            self.fields["product"].queryset = Product.objects.filter(
                company=company,
                is_active=True,
            )
            self.fields["warehouse"].queryset = Warehouse.objects.filter(
                site__company=company,
                is_active=True,
            )


class StockIssueForm(forms.Form):
    product = forms.ModelChoiceField(queryset=Product.objects.none())
    warehouse = forms.ModelChoiceField(queryset=Warehouse.objects.none())
    quantity = forms.DecimalField(min_value=0.001, max_digits=18, decimal_places=3)
    unit_cost = forms.DecimalField(min_value=0, max_digits=18, decimal_places=2)
    reference_number = forms.CharField(max_length=60)
    description = forms.CharField(required=False, widget=forms.Textarea)

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        if company:
            self.fields["product"].queryset = Product.objects.filter(
                company=company,
                is_active=True,
            )
            self.fields["warehouse"].queryset = Warehouse.objects.filter(
                site__company=company,
                is_active=True,
            )


class StockTransferForm(forms.Form):
    product = forms.ModelChoiceField(queryset=Product.objects.none())
    source_warehouse = forms.ModelChoiceField(queryset=Warehouse.objects.none())
    destination_warehouse = forms.ModelChoiceField(queryset=Warehouse.objects.none())
    quantity = forms.DecimalField(min_value=0.001, max_digits=18, decimal_places=3)
    reference_number = forms.CharField(max_length=60)
    description = forms.CharField(required=False, widget=forms.Textarea)

    def __init__(self, *args, company=None, **kwargs):
        super().__init__(*args, **kwargs)

        if company:
            self.fields["product"].queryset = Product.objects.filter(
                company=company,
                is_active=True,
            )
            warehouses = Warehouse.objects.filter(
                site__company=company,
                is_active=True,
            )
            self.fields["source_warehouse"].queryset = warehouses
            self.fields["destination_warehouse"].queryset = warehouses

    def clean(self):
        cleaned = super().clean()

        source = cleaned.get("source_warehouse")
        destination = cleaned.get("destination_warehouse")

        if source and destination and source == destination:
            raise forms.ValidationError(
                "Source and destination warehouses must be different."
            )

        return cleaned