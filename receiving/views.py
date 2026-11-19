from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.access import get_employee_profile, can_access_department
from core.models import Company, Department

from .models import GoodsReceipt
from .forms import GoodsReceiptForm
from .services import confirm_goods_receipt


def get_receiving_company(user, company_id=None, write=False):
    """
    Identify the user's company and verify Inventory access.
    """

    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied(
            "You are not authorised to access this operation."
        )

    if user.is_superuser:
        if not company_id:
            raise PermissionDenied(
                "Select a company before performing this operation."
            )

        company = get_object_or_404(
            Company,
            pk=company_id,
            is_active=True,
        )

    else:
        profile = get_employee_profile(user)

        if not profile:
            raise PermissionDenied(
                "You do not have an active employee profile."
            )

        company = profile.company

    department = get_object_or_404(
        Department,
        company=company,
        code="INVENTORY",
        is_active=True,
    )

    if not can_access_department(
        user,
        department,
        write=write,
    ):
        raise PermissionDenied(
            "You are not authorised to access this Inventory operation."
        )

    return company


@login_required
def goods_receipt_list(request):
    """
    Display goods receipts belonging to the selected company.
    """

    company = get_receiving_company(
        request.user,
        company_id=request.GET.get("company"),
        write=False,
    )

    receipts = (
        GoodsReceipt.objects
        .filter(
            weighbridge_ticket__inspection__purchase_order_line__purchase_order__company=company
        )
        .select_related(
            "warehouse",
            "weighbridge_ticket",
            "weighbridge_ticket__inspection",
            "received_by",
        )
        .order_by("-id")
    )

    return render(
        request,
        "receiving/goods_receipt_list.html",
        {
            "receipts": receipts,
            "company": company,
        },
    )


@login_required
def goods_receipt_create(request):
    """
    Create a draft goods receipt.
    Stock is not updated until the receipt is confirmed.
    """

    company = get_receiving_company(
        request.user,
        company_id=request.GET.get("company"),
        write=True,
    )

    if request.method == "POST":
        form = GoodsReceiptForm(
            request.POST,
            company=company,
        )

        if form.is_valid():
            receipt = form.save(commit=False)
            receipt.received_by = request.user
            receipt.status = GoodsReceipt.Status.DRAFT

            try:
                receipt.full_clean()
                receipt.save()

            except ValidationError as error:
                form.add_error(None, error)

            else:
                messages.success(
                    request,
                    "Goods receipt saved as a draft. "
                    "Inventory has not yet been updated.",
                )

                return redirect(
                    f"{reverse('receiving:goods_receipt_list')}?company={company.pk}"
                )

    else:
        form = GoodsReceiptForm(company=company)

    return render(
        request,
        "receiving/goods_receipt_form.html",
        {
            "form": form,
            "company": company,
        },
    )


@login_required
@require_POST
def goods_receipt_confirm(request, receipt_id):
    """
    Confirm a draft receipt and update inventory through the service.
    """

    receipt = get_object_or_404(
        GoodsReceipt.objects.select_related(
            "weighbridge_ticket__inspection__purchase_order_line__purchase_order"
        ),
        pk=receipt_id,
    )

    purchase_order = (
        receipt.weighbridge_ticket
        .inspection
        .purchase_order_line
        .purchase_order
    )

    company = purchase_order.company

    user_company = get_receiving_company(
        request.user,
        company_id=company.pk if request.user.is_superuser else None,
        write=True,
    )

    if user_company.pk != company.pk:
        raise PermissionDenied(
            "This receipt belongs to another company."
        )

    try:
        confirm_goods_receipt(
            receipt_id=receipt.pk,
            user=request.user,
        )

    except ValidationError as error:
        messages.error(
            request,
            " ".join(error.messages),
        )

    else:
        messages.success(
            request,
            "Goods receipt confirmed and inventory updated successfully.",
        )

    return redirect(
        f"{reverse('receiving:goods_receipt_list')}?company={company.pk}"
    )