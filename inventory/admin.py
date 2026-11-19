from django.contrib import admin

from .models import (
    ProductCategory,
    Product,
    StockBalance,
    StockMovement,
)


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "company", "is_active")
    search_fields = ("name", "code")
    list_filter = ("company", "is_active")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "category",
        "unit",
        "company",
        "is_active",
    )
    search_fields = ("code", "name")
    list_filter = ("company", "category", "unit", "is_active")


@admin.register(StockBalance)
class StockBalanceAdmin(admin.ModelAdmin):
    list_display = ("product", "warehouse", "quantity")
    search_fields = ("product__name", "product__code")
    list_filter = ("warehouse",)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "reference_number",
        "product",
        "movement_type",
        "quantity",
        "unit_cost",
        "created_by",
        "created_at",
    )
    search_fields = (
        "reference_number",
        "product__name",
        "product__code",
    )
    list_filter = ("movement_type", "created_at")

    readonly_fields = (
        "product",
        "movement_type",
        "source_warehouse",
        "destination_warehouse",
        "quantity",
        "unit_cost",
        "reference_number",
        "description",
        "created_by",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False