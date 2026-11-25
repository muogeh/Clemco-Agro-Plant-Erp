from django.db import models
from django.core.exceptions import ValidationError
from core.models import Company, Site
from inventory.models import Product


class Supplier(models.Model):
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "name"],
                name="unique_supplier_per_company",
            )
        ]

    def __str__(self):
        return self.name


class PurchaseOrder(models.Model):

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        APPROVED = "APPROVED", "Approved"
        PARTIAL = "PARTIAL", "Partially Received"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    site = models.ForeignKey(Site, on_delete=models.PROTECT)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT)
    order_number = models.CharField(max_length=40, unique=True)
    order_date = models.DateField()
    expected_delivery_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        related_name="purchase_orders_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
        related_name="purchase_orders_approved",
    )
    approved_at = models.DateTimeField(null=True, blank=True, editable=False)

    @property
    def total_amount(self):
        return sum((line.total_amount for line in self.lines.all()), 0)

    def clean(self):
        if self.supplier_id and self.company_id:
            if self.supplier.company_id != self.company_id:
                raise ValidationError("Supplier belongs to another company.")

        if self.site_id and self.company_id:
            if self.site.company_id != self.company_id:
                raise ValidationError("Site belongs to another company.")

    def __str__(self):
        return self.order_number


class PurchaseOrderLine(models.Model):
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name="lines",
    )
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=18, decimal_places=3)
    unit_price = models.DecimalField(max_digits=18, decimal_places=2)

    @property
    def total_amount(self):
        return self.quantity * self.unit_price

    def clean(self):
        # Missing or invalid numbers are reported by the form fields themselves.
        if self.quantity is None or self.unit_price is None:
            return

        if self.quantity <= 0:
            raise ValidationError("Order quantity must be greater than zero.")

        if self.unit_price < 0:
            raise ValidationError("Unit price cannot be negative.")

        if self.product_id and self.purchase_order_id:
            if self.product.company_id != self.purchase_order.company_id:
                raise ValidationError("Product belongs to another company.")

    def __str__(self):
        return f"{self.purchase_order.order_number} - {self.product.name}"