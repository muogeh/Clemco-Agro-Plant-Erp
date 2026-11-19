from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class ProductCategory(models.Model):
    company = models.ForeignKey(
        "core.Company",
        on_delete=models.PROTECT,
        related_name="inventory_categories",
    )
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=30)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="unique_inventory_category_code",
            )
        ]

    def __str__(self):
        return self.name


class Product(models.Model):
    UNIT_CHOICES = [
        ("KG", "Kilogram"),
        ("TON", "Metric tonne"),
        ("LITRE", "Litre"),
        ("BAG", "Bag"),
        ("PIECE", "Piece"),
        ("PACK", "Pack"),
        ("UNIT", "Unit"),
    ]

    company = models.ForeignKey(
        "core.Company",
        on_delete=models.PROTECT,
        related_name="inventory_products",
    )
    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.PROTECT,
        related_name="products",
    )
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    unit = models.CharField(max_length=10, choices=UNIT_CHOICES)
    reorder_level = models.DecimalField(
        max_digits=18,
        decimal_places=3,
        default=0,
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="unique_inventory_product_code",
            ),
            models.CheckConstraint(
                condition=Q(reorder_level__gte=0),
                name="product_reorder_level_nonnegative",
            ),
        ]

    def clean(self):
        if self.category_id and self.company_id:
            if self.category.company_id != self.company_id:
                raise ValidationError(
                    "The product category must belong to the same company."
                )

    def __str__(self):
        return f"{self.code} - {self.name}"


class StockBalance(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="stock_balances",
    )
    warehouse = models.ForeignKey(
        "core.Warehouse",
        on_delete=models.PROTECT,
        related_name="stock_balances",
    )
    quantity = models.DecimalField(
        max_digits=18,
        decimal_places=3,
        default=0,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "warehouse"],
                name="unique_product_warehouse_balance",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=0),
                name="stock_balance_nonnegative",
            ),
        ]

    def clean(self):
        if self.product_id and self.warehouse_id:
            warehouse_company_id = self.warehouse.site.company_id

            if self.product.company_id != warehouse_company_id:
                raise ValidationError(
                    "Product and warehouse must belong to the same company."
                )

    def __str__(self):
        return (
            f"{self.product.name} - "
            f"{self.warehouse.name}: {self.quantity}"
        )


class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ("RECEIPT", "Stock Receipt"),
        ("ISSUE", "Stock Issue"),
        ("TRANSFER", "Warehouse Transfer"),
    ]

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )
    movement_type = models.CharField(
        max_length=15,
        choices=MOVEMENT_TYPES,
    )
    source_warehouse = models.ForeignKey(
        "core.Warehouse",
        on_delete=models.PROTECT,
        related_name="stock_movements_out",
        null=True,
        blank=True,
    )
    destination_warehouse = models.ForeignKey(
        "core.Warehouse",
        on_delete=models.PROTECT,
        related_name="stock_movements_in",
        null=True,
        blank=True,
    )
    quantity = models.DecimalField(
        max_digits=18,
        decimal_places=3,
    )
    unit_cost = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )
    reference_number = models.CharField(max_length=60)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="inventory_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="stock_movement_quantity_positive",
            ),
            models.CheckConstraint(
                condition=Q(unit_cost__gte=0),
                name="stock_movement_cost_nonnegative",
            ),
        ]

    def clean(self):
        if self.product_id:
            company_id = self.product.company_id

            for warehouse in [
                self.source_warehouse,
                self.destination_warehouse,
            ]:
                if warehouse and warehouse.site.company_id != company_id:
                    raise ValidationError(
                        "The warehouse and product must belong to the same company."
                    )

        if self.movement_type == "RECEIPT":
            if self.source_warehouse or not self.destination_warehouse:
                raise ValidationError(
                    "A receipt requires a destination warehouse only."
                )

        elif self.movement_type == "ISSUE":
            if not self.source_warehouse or self.destination_warehouse:
                raise ValidationError(
                    "An issue requires a source warehouse only."
                )

        elif self.movement_type == "TRANSFER":
            if not self.source_warehouse or not self.destination_warehouse:
                raise ValidationError(
                    "A transfer requires both warehouses."
                )

            if self.source_warehouse_id == self.destination_warehouse_id:
                raise ValidationError(
                    "Source and destination warehouses must be different."
                )

    @property
    def total_value(self):
        return self.quantity * self.unit_cost

    def __str__(self):
        return f"{self.reference_number} - {self.product.name}"