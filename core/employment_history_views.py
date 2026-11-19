from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect

from .models import EmployeeEmploymentHistory
from .access import (
    get_employee_profile,
    get_role_code,
    can_access_department,
)
from .employee_management_views import employee_queryset_for_user
from .employment_history_forms import EmployeeEmploymentHistoryForm


def can_record_employment_history(user, employee):
    """
    Only authorised HR and system-management roles can
    create employment history records.
    """

    if user.is_superuser and user.is_active:
        return True

    profile = get_employee_profile(user)

    if not profile:
        return False

    if profile.company_id != employee.company_id:
        return False

    return get_role_code(user) in [
        "SYSTEM_ADMIN",
        "HR_MANAGER",
    ]


@login_required
def employment_history_list(request, employee_id):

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
            "You are not authorised to view this employee's records."
        )

    history = (
        employee.employment_history
        .select_related(
            "recorded_by",
            "previous_department",
            "new_department",
            "previous_site",
            "new_site",
            "previous_role",
            "new_role",
        )
        .all()
    )

    return render(
        request,
        "core/employment_history_list.html",
        {
            "employee": employee,
            "history": history,
            "can_record": can_record_employment_history(
                request.user,
                employee,
            ),
        },
    )


@login_required
def employment_history_add(request, employee_id):

    employee = get_object_or_404(
        employee_queryset_for_user(request.user),
        pk=employee_id,
    )

    if not can_record_employment_history(
        request.user,
        employee,
    ):
        raise PermissionDenied(
            "Only authorised HR or system administrators can record employment events."
        )

    if request.method == "POST":

        form = EmployeeEmploymentHistoryForm(
            request.POST,
            employee=employee,
        )

        if form.is_valid():

            try:
                with transaction.atomic():

                    history_record = form.save(commit=False)
                    history_record.employee = employee
                    history_record.recorded_by = request.user

                    history_record.full_clean()
                    history_record.save()

                    # Apply approved organisational changes
                    # to the employee's current profile.
                    event_type = history_record.event_type

                    if event_type in [
                        "PROMOTION",
                        "APPOINTMENT",
                        "JOB_CHANGE",
                    ] and history_record.new_job_title:

                        employee.job_title = (
                            history_record.new_job_title
                        )

                    if history_record.new_department:
                        employee.department = (
                            history_record.new_department
                        )

                    if history_record.new_site:
                        employee.site = history_record.new_site

                    if history_record.new_role:
                        employee.role = history_record.new_role

                    employee.full_clean()
                    employee.save()

                messages.success(
                    request,
                    "Employment history recorded successfully.",
                )

                return redirect(
                    "employment_history_list",
                    employee_id=employee.id,
                )

            except Exception:
                messages.error(
                    request,
                    "The employment record could not be saved. No changes were completed. Please check the information and try again.",
                )

    else:
        form = EmployeeEmploymentHistoryForm(
            employee=employee,
        )

    return render(
        request,
        "core/employment_history_add.html",
        {
            "employee": employee,
            "form": form,
        },
    )