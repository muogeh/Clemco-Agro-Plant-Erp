from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import Department
from .access import get_employee_profile, get_role_code
from .employee_management_views import employee_queryset_for_user


@login_required
def organisational_chart(request):
    """
    Display reporting relationships for employees the user is allowed to see.
    """

    if request.user.is_superuser:
        departments = Department.objects.filter(
            is_active=True,
        ).order_by("name")
    else:
        profile = get_employee_profile(request.user)

        if not profile:
            departments = Department.objects.none()
        elif get_role_code(request.user) in [
            "SYSTEM_ADMIN",
            "MANAGING_DIRECTOR",
            "HR_MANAGER",
            "INTERNAL_AUDITOR",
        ]:
            departments = Department.objects.filter(
                company=profile.company,
                is_active=True,
            ).order_by("name")
        else:
            departments = Department.objects.filter(
                pk=profile.department_id,
                is_active=True,
            )

    visible_employees = employee_queryset_for_user(
        request.user
    ).filter(
        employment_status="ACTIVE",
    ).order_by(
        "department__name",
        "reports_to__user__first_name",
        "user__first_name",
        "user__last_name",
    )

    chart_departments = []

    for department in departments:
        department_employees = visible_employees.filter(
            department=department,
        )

        if department_employees.exists():
            chart_departments.append({
                "department": department,
                "employees": department_employees,
            })

    return render(
        request,
        "core/organisational_chart.html",
        {
            "chart_departments": chart_departments,
        },
    )