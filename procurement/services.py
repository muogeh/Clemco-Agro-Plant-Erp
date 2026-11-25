from django.utils import timezone

from .models import PurchaseOrder


def next_order_number():
    """Return the next free order number, such as PO-2026-0001."""

    prefix = f"PO-{timezone.localdate().year}-"

    existing = PurchaseOrder.objects.filter(order_number__startswith=prefix)
    sequence = existing.count() + 1

    number = f"{prefix}{sequence:04d}"

    while PurchaseOrder.objects.filter(order_number=number).exists():
        sequence += 1
        number = f"{prefix}{sequence:04d}"

    return number
