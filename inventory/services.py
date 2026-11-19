from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction

from core.access import get_employee_profile, can_access_department
from core.models import Department

from .models import Product, StockBalance, StockMovement


def validate_quantity(quantity):
    """Ensure stock quantity is a valid positive decimal."""

    try:
        quantity = Decimal(str(quantity))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError("Enter a valid stock quantity.")

    if not quantity.is_finite() or quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")

    return quantity


def validate_cost(unit_cost):
    """Ensure unit cost is a valid non-negative decimal."""

    try:
        unit_cost = Decimal(str(unit_cost))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError("Enter a valid unit cost.")

    if not unit_cost.is_finite() or unit_cost < 0:
        raise ValidationError("Unit cost cannot be negative.")

    return unit_cost


def validate_reference(reference_number):
    """Ensure every stock movement has a valid reference."""

    if not isinstance(reference_number, str):
        raise ValidationError("A valid reference number is required.")

    reference_number = reference_number.strip()

    if not reference_number:
        raise ValidationError("A reference number is required.")

    return reference_number


def require_inventory_write_access(user, company):
    """
    Enforce Inventory write permission inside the stock service.

    A user must be an active employee of the relevant company
    and must have authorised Inventory write access.
    """

    if not user or not user.is_authenticated or not user.is_active:
        raise ValidationError("An active authorised user is required.")

    if user.is_superuser:
        return

    profile = get_employee_profile(user)

    if not profile:
        raise ValidationError("You do not have an active ERP employee profile.")

    if profile.company_id != company.pk:
        raise ValidationError("You cannot modify another company's stock.")

    department = Department.objects.filter(
        company=company,
        code="INVENTORY",
        is_active=True,
    ).first()

    if not department:
        raise ValidationError("The Inventory department is unavailable.")

    if not can_access_department(user, department, write=True):
        raise ValidationError(
            "You are not authorised to perform Inventory operations."
        )


def get_company_warehouse(product, warehouse):
    """Validate product and warehouse status and company ownership."""

    if not product or not warehouse:
        raise ValidationError("A valid product and warehouse are required.")

    if not product.is_active:
        raise ValidationError("This product is inactive.")

    if not warehouse.is_active:
        raise ValidationError("This warehouse is inactive.")

    if warehouse.site.company_id != product.company_id:
        raise ValidationError(
            "The product and warehouse belong to different companies."
        )


def get_or_create_balance(product, warehouse):
    """Get an existing balance or safely create an opening zero balance."""

    balance, created = StockBalance.objects.get_or_create(
        product=product,
        warehouse=warehouse,
        defaults={"quantity": Decimal("0")},
    )

    return StockBalance.objects.select_for_update().get(pk=balance.pk)


@transaction.atomic
def receive_stock(
    product,
    warehouse,
    quantity,
    unit_cost,
    reference_number,
    user,
    description="",
):
    """Increase stock and create a receipt movement."""

    quantity = validate_quantity(quantity)
    unit_cost = validate_cost(unit_cost)
    reference_number = validate_reference(reference_number)

    get_company_warehouse(product, warehouse)
    require_inventory_write_access(user, product.company)

    balance = get_or_create_balance(product, warehouse)

    balance.quantity += quantity
    balance.full_clean()
    balance.save(update_fields=["quantity"])

    movement = StockMovement(
        product=product,
        movement_type="RECEIPT",
        destination_warehouse=warehouse,
        quantity=quantity,
        unit_cost=unit_cost,
        reference_number=reference_number,
        description=description,
        created_by=user,
    )

    movement.full_clean()
    movement.save()

    return movement


@transaction.atomic
def issue_stock(
    product,
    warehouse,
    quantity,
    unit_cost,
    reference_number,
    user,
    description="",
):
    """Reduce stock and create an issue movement."""

    quantity = validate_quantity(quantity)
    unit_cost = validate_cost(unit_cost)
    reference_number = validate_reference(reference_number)

    get_company_warehouse(product, warehouse)
    require_inventory_write_access(user, product.company)

    try:
        balance = StockBalance.objects.select_for_update().get(
            product=product,
            warehouse=warehouse,
        )
    except StockBalance.DoesNotExist:
        raise ValidationError(
            "There is no stock balance for this product in this warehouse."
        )

    if balance.quantity < quantity:
        raise ValidationError(
            f"Insufficient stock. Available quantity: {balance.quantity}"
        )

    balance.quantity -= quantity
    balance.full_clean()
    balance.save(update_fields=["quantity"])

    movement = StockMovement(
        product=product,
        movement_type="ISSUE",
        source_warehouse=warehouse,
        quantity=quantity,
        unit_cost=unit_cost,
        reference_number=reference_number,
        description=description,
        created_by=user,
    )

    movement.full_clean()
    movement.save()

    return movement


@transaction.atomic
def transfer_stock(
    product,
    source_warehouse,
    destination_warehouse,
    quantity,
    reference_number,
    user,
    description="",
):
    """Transfer stock between two warehouses."""

    quantity = validate_quantity(quantity)
    reference_number = validate_reference(reference_number)

    get_company_warehouse(product, source_warehouse)
    get_company_warehouse(product, destination_warehouse)

    require_inventory_write_access(user, product.company)

    if source_warehouse.pk == destination_warehouse.pk:
        raise ValidationError(
            "You cannot transfer stock to the same warehouse."
        )

    # Create the destination balance if it does not exist.
    destination_balance, created = StockBalance.objects.get_or_create(
        product=product,
        warehouse=destination_warehouse,
        defaults={"quantity": Decimal("0")},
    )

    # Lock balances in a consistent order to reduce deadlock risk.
    balance_ids = sorted([
        destination_balance.pk,
    ])

    source_balance = StockBalance.objects.filter(
        product=product,
        warehouse=source_warehouse,
    ).first()

    if source_balance is None:
        raise ValidationError(
            "The source warehouse has no stock balance."
        )

    balance_ids.append(source_balance.pk)
    balance_ids.sort()

    locked_balances = list(
        StockBalance.objects.select_for_update()
        .filter(pk__in=balance_ids)
        .order_by("pk")
    )

    balances = {balance.pk: balance for balance in locked_balances}

    source_balance = balances[source_balance.pk]
    destination_balance = balances[destination_balance.pk]

    if source_balance.quantity < quantity:
        raise ValidationError(
            f"Insufficient stock. Available quantity: "
            f"{source_balance.quantity}"
        )

    source_balance.quantity -= quantity
    destination_balance.quantity += quantity

    source_balance.full_clean()
    destination_balance.full_clean()

    source_balance.save(update_fields=["quantity"])
    destination_balance.save(update_fields=["quantity"])

    movement = StockMovement(
        product=product,
        movement_type="TRANSFER",
        source_warehouse=source_warehouse,
        destination_warehouse=destination_warehouse,
        quantity=quantity,
        unit_cost=Decimal("0"),
        reference_number=reference_number,
        description=description,
        created_by=user,
    )

    movement.full_clean()
    movement.save()

    return movement
