from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.access import can_access_department, get_employee_profile
from core.models import Company, Department

from .forms import QualityInspectionForm
from .models import QualityInspection


def get_quality_company(user, company_id=None, write=False):
    """
    Identify the user's company and verify Quality Control access.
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
        code="QUALITY",
        is_active=True,
    )

    if not can_access_department(user, department, write=write):
        raise PermissionDenied(
            "You are not authorised to access this Quality Control operation."
        )

    return company


def user_can_record(user, company):
    """True when the user may create or change inspections."""

    try:
        get_quality_company(
            user,
            company_id=company.pk if user.is_superuser else None,
            write=True,
        )
    except PermissionDenied:
        return False

    return True


def list_url(company):
    return f"{reverse('quality:inspection_list')}?company={company.pk}"


@login_required
def inspection_list(request):
    """Show the quality inspections of the selected company."""

    company = get_quality_company(
        request.user,
        company_id=request.GET.get("company"),
        write=False,
    )

    inspections = (
        QualityInspection.objects
        .filter(purchase_order_line__purchase_order__company=company)
        .select_related(
            "purchase_order_line__purchase_order",
            "purchase_order_line__product",
            "inspected_by",
        )
        .order_by("-id")
    )

    return render(
        request,
        "quality/inspection_list.html",
        {
            "inspections": inspections,
            "company": company,
            "can_record": user_can_record(request.user, company),
        },
    )


@login_required
def inspection_create(request):
    """Record a new quality inspection."""

    company = get_quality_company(
        request.user,
        company_id=request.GET.get("company"),
        write=True,
    )

    if request.method == "POST":
        form = QualityInspectionForm(request.POST, company=company)

        if form.is_valid():
            inspection = form.save(commit=False)
            inspection.inspected_by = request.user

            try:
                inspection.full_clean()
                inspection.save()

            except ValidationError as error:
                form.add_error(None, error)

            else:
                messages.success(request, "Quality inspection recorded.")
                return redirect(list_url(company))

    else:
        form = QualityInspectionForm(company=company)

    return render(
        request,
        "quality/inspection_form.html",
        {"form": form, "company": company, "editing": False},
    )


@login_required
def inspection_edit(request, inspection_id):
    """
    Record the decision on a pending inspection.
    A decided inspection is final, because the weighbridge ticket
    and the goods receipt depend on it.
    """

    company = get_quality_company(
        request.user,
        company_id=request.GET.get("company"),
        write=True,
    )

    inspection = get_object_or_404(
        QualityInspection,
        pk=inspection_id,
        purchase_order_line__purchase_order__company=company,
    )

    if inspection.decision != QualityInspection.Decision.PENDING:
        messages.error(
            request,
            "A decided inspection cannot be changed.",
        )
        return redirect(list_url(company))

    if request.method == "POST":
        form = QualityInspectionForm(
            request.POST,
            instance=inspection,
            company=company,
        )

        if form.is_valid():
            inspection = form.save(commit=False)
            inspection.inspected_by = request.user

            try:
                inspection.full_clean()
                inspection.save()

            except ValidationError as error:
                form.add_error(None, error)

            else:
                messages.success(request, "Quality inspection updated.")
                return redirect(list_url(company))

    else:
        form = QualityInspectionForm(instance=inspection, company=company)

    return render(
        request,
        "quality/inspection_form.html",
        {"form": form, "company": company, "editing": True},
    )
