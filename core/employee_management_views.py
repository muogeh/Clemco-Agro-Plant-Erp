from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, get_object_or_404, redirect

from .models import EmployeeProfile, EmployeeChangeHistory
from .access import (
    get_employee_profile,
    get_role_code,
    can_manage_employee,
    can_access_department,
)
from .employee_management_forms import EmployeeManagementForm
from .employee_records_services import (
    employee_snapshot,
    record_employee_changes,
)


def employee_queryset_for_user(user):
    """
    Return only employee records the logged-in user is allowed to see.
    """

    if user.is_superuser:
        return EmployeeProfile.objects.select_related(
            "user",
            "company",
            "site",
            "department",
            "role",
            "reports_to",
        ).all()

    profile = get_employee_profile(user)

    if not profile:
        return EmployeeProfile.objects.none()

    role_code = get_role_code(user)

    employees = EmployeeProfile.objects.filter(
        company=profile.company,
    )

    if role_code in [
        "SYSTEM_ADMIN",
        "MANAGING_DIRECTOR",
        "HR_MANAGER",
        "INTERNAL_AUDITOR",
    ]:
        pass
    else:
        employees = employees.filter(
            department=profile.department,
        )

    return employees.select_related(
        "user",
        "company",
        "site",
        "department",
        "role",
        "reports_to",
    )


@login_required
def employee_list(request):
    employees = employee_queryset_for_user(request.user)

    search = request.GET.get("search", "").strip()

    if search:
        employees = employees.filter(
            Q(employee_number__icontains=search)
            | Q(user__username__icontains=search)
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(job_title__icontains=search)
        )

    status = request.GET.get("status", "").strip()

    valid_statuses = {
        choice[0] for choice in EmployeeProfile.EmploymentStatus.choices
    }

    if status in valid_statuses:
        employees = employees.filter(employment_status=status)

    employees = employees.order_by("employee_number")

    return render(
        request,
        "core/employee_list.html",
        {
            "employees": employees,
            "search": search,
            "selected_status": status,
            "status_choices": EmployeeProfile.EmploymentStatus.choices,
        },
    )


@login_required
def employee_detail(request, employee_id):
    employee = get_object_or_404(
        employee_queryset_for_user(request.user),
        pk=employee_id,
    )

    if not can_access_department(
        request.user,
        employee.department,
        write=False,
    ):
        raise PermissionDenied(
            "You are not authorised to view this employee."
        )

    return render(
        request,
        "core/employee_detail.html",
        {
            "employee": employee,
            "can_edit": can_manage_employee(request.user, employee),
        },
    )


@login_required
def employee_edit(request, employee_id):
    employee = get_object_or_404(
        EmployeeProfile.objects.select_related("user"),
        pk=employee_id,
    )

    if not can_manage_employee(request.user, employee):
        raise PermissionDenied(
            "You are not authorised to edit this employee."
        )

    if request.method == "POST":
        form = EmployeeManagementForm(
    request.POST,
    request.FILES,
    instance=employee,
    request_user=request.user,
)

        if form.is_valid():
            try:
                with transaction.atomic():
                    old_snapshot = employee_snapshot(employee)
                    updated_employee = form.save()

                    changes_count = record_employee_changes(
                        updated_employee,
                        old_snapshot,
                        request.user,
                    )

                if changes_count:
                    messages.success(
                        request,
                        f"Employee information updated. "
                        f"{changes_count} change(s) recorded in history.",
                    )
                else:
                    messages.info(
                        request,
                        "No employee information changes were detected.",
                    )

                return redirect(
                    "employee_detail",
                    employee_id=employee.id,
                )

            except Exception:
                messages.error(
                    request,
                    "The employee update could not be completed. "
                    "No changes were saved. Please try again.",
                )

    else:
        form = EmployeeManagementForm(
            instance=employee,
            request_user=request.user,
        )

    return render(
        request,
        "core/employee_edit.html",
        {
            "form": form,
            "employee": employee,
        },
    )


@login_required
def employee_history(request, employee_id):
    employee = get_object_or_404(
        employee_queryset_for_user(request.user),
        pk=employee_id,
    )

    if not can_access_department(
        request.user,
        employee.department,
        write=False,
    ):
        raise PermissionDenied(
            "You are not authorised to view this employee's history."
        )

    history = EmployeeChangeHistory.objects.filter(
        employee=employee,
    ).select_related(
        "changed_by",
    ).order_by("-created_at")

    return render(
        request,
        "core/employee_history.html",
        {
            "employee": employee,
            "history": history,
        },
    )