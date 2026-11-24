from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.access import can_access_department, get_employee_profile
from core.models import Company, Department

from .forms import WeighbridgeTicketForm
from .models import WeighbridgeTicket


def get_weighbridge_company(user, company_id=None, write=False):
    """
    Identify the user's company and verify Weighbridge access.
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
        code="WEIGHBRIDGE",
        is_active=True,
    )

    if not can_access_department(user, department, write=write):
        raise PermissionDenied(
            "You are not authorised to access this Weighbridge operation."
        )

    return company


def user_can_record(user, company):
    """True when the user may record weighbridge tickets."""

    try:
        get_weighbridge_company(
            user,
            company_id=company.pk if user.is_superuser else None,
            write=True,
        )
    except PermissionDenied:
        return False

    return True


def list_url(company):
    return f"{reverse('weighbridge:ticket_list')}?company={company.pk}"


@login_required
def ticket_list(request):
    """Show the weighbridge tickets of the selected company."""

    company = get_weighbridge_company(
        request.user,
        company_id=request.GET.get("company"),
        write=False,
    )

    tickets = (
        WeighbridgeTicket.objects
        .filter(inspection__purchase_order_line__purchase_order__company=company)
        .select_related(
            "inspection__purchase_order_line__purchase_order",
            "inspection__purchase_order_line__product",
            "recorded_by",
        )
        .order_by("-id")
    )

    return render(
        request,
        "weighbridge/ticket_list.html",
        {
            "tickets": tickets,
            "company": company,
            "can_record": user_can_record(request.user, company),
        },
    )


@login_required
def ticket_create(request):
    """
    Record a weighbridge ticket for material that Quality Control approved.
    A ticket cannot be edited afterwards, because the goods receipt depends on it.
    """

    company = get_weighbridge_company(
        request.user,
        company_id=request.GET.get("company"),
        write=True,
    )

    if request.method == "POST":
        form = WeighbridgeTicketForm(request.POST, company=company)

        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.recorded_by = request.user

            try:
                ticket.full_clean()
                ticket.save()

            except ValidationError as error:
                form.add_error(None, error)

            else:
                messages.success(
                    request,
                    "Weighbridge ticket recorded. "
                    "Net weight was calculated automatically.",
                )
                return redirect(list_url(company))

    else:
        form = WeighbridgeTicketForm(company=company)

    return render(
        request,
        "weighbridge/ticket_form.html",
        {"form": form, "company": company},
    )
