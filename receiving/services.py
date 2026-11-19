from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from inventory.services import receive_stock
from procurement.models import PurchaseOrder, PurchaseOrderLine

from .models import GoodsReceipt


def convert_weight_to_product_unit(weight_kg, product_unit):
    """
    Weighbridge records bulk material in kilograms.
    Convert the net weight to the product's inventory unit.
    """
    weight_kg = Decimal(str(weight_kg))

    if product_unit == "KG":
        return weight_kg

    if product_unit == "TON":
        return weight_kg / Decimal("1000")

    raise ValidationError(
        "Automatic weighbridge receiving currently supports "
        "products measured in KG or TON only."
    )


@transaction.atomic
def confirm_goods_receipt(receipt_id, user):
    """
    Confirm a warehouse receipt and automatically update inventory.

    Stock is posted only once, after all receiving checks pass.
    """

    try:
        receipt = (
            GoodsReceipt.objects
            .select_for_update()
            .select_related(
                "warehouse__site",
                "weighbridge_ticket__inspection__purchase_order_line__product",
                "weighbridge_ticket__inspection__purchase_order_line__purchase_order",
            )
            .get(pk=receipt_id)
        )
    except GoodsReceipt.DoesNotExist:
        raise ValidationError("Goods receipt was not found.")

    if receipt.status == GoodsReceipt.Status.CONFIRMED:
        raise ValidationError(
            "This goods receipt has already been confirmed."
        )

    ticket = receipt.weighbridge_ticket
    inspection = ticket.inspection

    # Lock the purchase order line and purchase order before
    # checking cumulative quantities.
    try:
        order_line = (
            PurchaseOrderLine.objects
            .select_for_update()
            .select_related("product")
            .get(pk=inspection.purchase_order_line_id)
        )

        purchase_order = (
            PurchaseOrder.objects
            .select_for_update()
            .get(pk=order_line.purchase_order_id)
        )
    except (PurchaseOrderLine.DoesNotExist, PurchaseOrder.DoesNotExist):
        raise ValidationError(
            "The purchase order or its product line could not be found."
        )

    product = order_line.product

    # Only approved purchase orders can receive goods.
    if purchase_order.status not in ("APPROVED", "PARTIAL"):
        raise ValidationError(
            "Goods can only be received against an approved "
            "or partially received purchase order."
        )

    if inspection.decision not in ("ACCEPTED", "PARTIAL"):
        raise ValidationError(
            "Quality Control has not approved this material."
        )

    if ticket.gross_weight <= 0:
        raise ValidationError(
            "Gross weight must be greater than zero."
        )

    if ticket.tare_weight < 0 or ticket.tare_weight >= ticket.gross_weight:
        raise ValidationError(
            "The weighbridge weights are invalid."
        )

    net_quantity = convert_weight_to_product_unit(
        ticket.net_weight,
        product.unit,
    )

    accepted_quantity = Decimal(str(inspection.accepted_quantity))
    warehouse_quantity = Decimal(str(receipt.received_quantity))

    if accepted_quantity <= 0:
        raise ValidationError(
            "Quality Control must record an accepted quantity."
        )

    if warehouse_quantity <= 0:
        raise ValidationError(
            "Warehouse received quantity must be greater than zero."
        )

    if net_quantity > accepted_quantity:
        raise ValidationError(
            "Weighbridge net weight exceeds the QC-approved quantity."
        )

    if warehouse_quantity > net_quantity:
        raise ValidationError(
            "Warehouse quantity cannot exceed the weighbridge net weight."
        )

    if not product.is_active:
        raise ValidationError("This product is inactive.")

    if not receipt.warehouse.is_active:
        raise ValidationError("This warehouse is inactive.")

    if receipt.warehouse.site.company_id != purchase_order.company_id:
        raise ValidationError(
            "The selected warehouse does not belong to this company."
        )

    if receipt.warehouse.site_id != purchase_order.site_id:
        raise ValidationError(
            "The selected warehouse is not at the purchase order delivery site."
        )

    # Calculate quantities already confirmed against this PO line.
    previous_receipts = (
        GoodsReceipt.objects
        .filter(
            weighbridge_ticket__inspection__purchase_order_line=order_line,
            status=GoodsReceipt.Status.CONFIRMED,
        )
        .aggregate(total=Sum("received_quantity"))
    )

    previously_received = previous_receipts["total"] or Decimal("0")

    total_received = previously_received + warehouse_quantity
    ordered_quantity = Decimal(str(order_line.quantity))

    if total_received > ordered_quantity:
        raise ValidationError(
            "This receipt would make the total received quantity "
            "exceed the purchase order line quantity."
        )

    # Use the purchase order price as the inventory unit cost.
    unit_cost = order_line.unit_price

    # Update inventory. This operation must succeed before confirmation.
    receive_stock(
        product=product,
        warehouse=receipt.warehouse,
        quantity=warehouse_quantity,
        unit_cost=unit_cost,
        reference_number=ticket.ticket_number,
        user=user,
        description=(
            f"Goods received against Purchase Order "
            f"{purchase_order.order_number}"
        ),
    )

    # Confirm the goods receipt.
    receipt.status = GoodsReceipt.Status.CONFIRMED
    receipt.received_by = user
    receipt.received_at = timezone.now()
    receipt.full_clean()
    receipt.save(
        update_fields=[
            "status",
            "received_by",
            "received_at",
        ]
    )

    # Update the purchase order based on all its lines.
    all_lines_completed = True

    for line in purchase_order.lines.all():
        line_received = (
            GoodsReceipt.objects
            .filter(
                weighbridge_ticket__inspection__purchase_order_line=line,
                status=GoodsReceipt.Status.CONFIRMED,
            )
            .aggregate(total=Sum("received_quantity"))["total"]
            or Decimal("0")
        )

        if line_received < Decimal(str(line.quantity)):
            all_lines_completed = False
            break

    new_status = (
        "COMPLETED" if all_lines_completed else "PARTIAL"
    )

    if purchase_order.status != new_status:
        purchase_order.status = new_status
        purchase_order.save(update_fields=["status"])

    return receipt