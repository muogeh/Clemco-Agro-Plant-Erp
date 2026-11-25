from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.access import (
    DEPARTMENT_MANAGER,
    can_access_department,
    get_employee_profile,
    get_role_code,
)
from core.models import Company, Department

from .forms import PurchaseOrderForm, PurchaseOrderLineFormSet, SupplierForm
from .models import PurchaseOrder, Supplier
from .services import next_order_number


def get_procurement_company(user, company_id=None, write=False):
    """
    Identify the user's company and verify Procurement access.
    """

    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied("You are not authorised to access this operation.")

    if user.is_superuser:
        if not company_id:
            raise PermissionDenied(
                "Select a company before performing this operation."
            )

        company = get_object_or_404(Company, pk=company_id, is_active=True)

    else:
        profile = get_employee_profile(user)

        if not profile:
            raise PermissionDenied("You do not have an active employee profile.")

        company = profile.company

    department = get_object_or_404(
        Department,
        company=company,
        code="PROC_LOG",
        is_active=True,
    )

    if not can_access_department(user, department, write=write):
        raise PermissionDenied(
            "You are not authorised to access this Procurement operation."
        )

    return company


def user_can_record(user, company):
    """True when the user may create or change suppliers and orders."""

    try:
        get_procurement_company(
            user,
            company_id=company.pk if user.is_superuser else None,
            write=True,
        )
    except PermissionDenied:
        return False

    return True


def user_can_approve(user, company):
    """
    Only the head of the Procurement department approves purchase orders.
    Administrators can approve too, for set-up and support.
    """

    if user.is_superuser:
        return True

    profile = get_employee_profile(user)

    return bool(
        profile
        and profile.company_id == company.pk
        and profile.department.code == "PROC_LOG"
        and get_role_code(user) == DEPARTMENT_MANAGER
    )


def order_list_url(company):
    return f"{reverse('procurement:order_list')}?company={company.pk}"


def order_detail_url(order):
    return (
        f"{reverse('procurement:order_detail', args=[order.pk])}"
        f"?company={order.company_id}"
    )


# ---------------------------------------------------------------- suppliers

@login_required
def supplier_list(request):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=False
    )

    return render(
        request,
        "procurement/supplier_list.html",
        {
            "suppliers": Supplier.objects.filter(company=company).order_by("name"),
            "company": company,
            "can_record": user_can_record(request.user, company),
        },
    )


@login_required
def supplier_create(request):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=True
    )

    form = SupplierForm(
        request.POST or None,
        instance=Supplier(company=company),
        company=company,
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Supplier saved.")
        return redirect(
            f"{reverse('procurement:supplier_list')}?company={company.pk}"
        )

    return render(
        request,
        "procurement/supplier_form.html",
        {"form": form, "company": company, "editing": False},
    )


@login_required
def supplier_edit(request, supplier_id):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=True
    )

    supplier = get_object_or_404(Supplier, pk=supplier_id, company=company)

    form = SupplierForm(request.POST or None, instance=supplier, company=company)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Supplier updated.")
        return redirect(
            f"{reverse('procurement:supplier_list')}?company={company.pk}"
        )

    return render(
        request,
        "procurement/supplier_form.html",
        {"form": form, "company": company, "editing": True},
    )


# ------------------------------------------------------------------- orders

@login_required
def order_list(request):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=False
    )

    orders = (
        PurchaseOrder.objects
        .filter(company=company)
        .select_related("supplier", "site", "created_by")
        .order_by("-id")
    )

    return render(
        request,
        "procurement/order_list.html",
        {
            "orders": orders,
            "company": company,
            "can_record": user_can_record(request.user, company),
        },
    )


@login_required
def order_detail(request, order_id):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=False
    )

    order = get_object_or_404(
        PurchaseOrder.objects.select_related(
            "supplier", "site", "created_by", "approved_by"
        ),
        pk=order_id,
        company=company,
    )

    is_draft = order.status == PurchaseOrder.Status.DRAFT
    can_record = user_can_record(request.user, company)
    own_order = order.created_by_id == request.user.pk

    return render(
        request,
        "procurement/order_detail.html",
        {
            "order": order,
            "lines": order.lines.select_related("product").all(),
            "company": company,
            "can_edit": can_record and is_draft,
            "can_approve": (
                is_draft
                and user_can_approve(request.user, company)
                and (request.user.is_superuser or not own_order)
            ),
            "approval_blocked_own": (
                is_draft
                and user_can_approve(request.user, company)
                and not request.user.is_superuser
                and own_order
            ),
        },
    )


def _save_order(request, company, order, editing):
    form = PurchaseOrderForm(
        request.POST or None, instance=order, company=company
    )
    formset = PurchaseOrderLineFormSet(
        request.POST or None,
        instance=order,
        form_kwargs={"company": company},
    )

    if request.method == "POST" and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            order = form.save(commit=False)

            if not editing:
                order.order_number = next_order_number()

            order.save()
            formset.instance = order
            formset.save()

        messages.success(
            request,
            "Purchase order saved as a draft. It must be approved before "
            "goods can be inspected and received.",
        )
        return None, order

    return {
        "form": form,
        "formset": formset,
        "company": company,
        "editing": editing,
    }, order


@login_required
def order_create(request):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=True
    )

    order = PurchaseOrder(
        company=company,
        created_by=request.user,
        status=PurchaseOrder.Status.DRAFT,
    )

    context, order = _save_order(request, company, order, editing=False)

    if context is None:
        return redirect(order_detail_url(order))

    return render(request, "procurement/order_form.html", context)


@login_required
def order_edit(request, order_id):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=True
    )

    order = get_object_or_404(PurchaseOrder, pk=order_id, company=company)

    if order.status != PurchaseOrder.Status.DRAFT:
        messages.error(request, "Only a draft purchase order can be changed.")
        return redirect(order_detail_url(order))

    context, order = _save_order(request, company, order, editing=True)

    if context is None:
        return redirect(order_detail_url(order))

    return render(request, "procurement/order_form.html", context)


@login_required
@require_POST
def order_approve(request, order_id):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=True
    )

    order = get_object_or_404(PurchaseOrder, pk=order_id, company=company)

    if not user_can_approve(request.user, company):
        raise PermissionDenied(
            "Only the head of the Procurement department can approve orders."
        )

    if order.created_by_id == request.user.pk and not request.user.is_superuser:
        messages.error(
            request,
            "You cannot approve a purchase order that you created.",
        )
        return redirect(order_detail_url(order))

    if order.status != PurchaseOrder.Status.DRAFT:
        messages.error(request, "Only a draft purchase order can be approved.")
        return redirect(order_detail_url(order))

    if not order.lines.exists():
        messages.error(request, "An order without product lines cannot be approved.")
        return redirect(order_detail_url(order))

    order.status = PurchaseOrder.Status.APPROVED
    order.approved_by = request.user
    order.approved_at = timezone.now()
    order.save(update_fields=["status", "approved_by", "approved_at"])

    messages.success(request, "Purchase order approved.")
    return redirect(order_detail_url(order))


@login_required
@require_POST
def order_cancel(request, order_id):
    company = get_procurement_company(
        request.user, company_id=request.GET.get("company"), write=True
    )

    order = get_object_or_404(PurchaseOrder, pk=order_id, company=company)

    if order.status != PurchaseOrder.Status.DRAFT:
        messages.error(request, "Only a draft purchase order can be cancelled.")
        return redirect(order_detail_url(order))

    order.status = PurchaseOrder.Status.CANCELLED
    order.save(update_fields=["status"])

    messages.success(request, "Purchase order cancelled.")
    return redirect(order_detail_url(order))
