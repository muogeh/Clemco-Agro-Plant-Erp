from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from core.models import EmployeeProfile


VALID_DEPARTMENTS = {
    "ADMIN_HR",
    "EHS",
    "FINANCE",
    "AUDIT",
    "INVENTORY",
    "MGMT",
    "PROC_LOG",
    "PRODUCTION",
    "QUALITY",
    "SALES",
    "WEIGHBRIDGE",
}


def get_employee_profile(user):
    """Get the employee profile belonging to a user."""

    if not user.is_authenticated or not user.is_active:
        return None

    try:
        return EmployeeProfile.objects.select_related(
            "department", "role", "company", "site"
        ).get(user=user)

    except EmployeeProfile.DoesNotExist:
        return None


def get_employee_department(user):
    profile = get_employee_profile(user)

    if profile is None or profile.department is None:
        return None

    return profile.department.code


def get_employee_role(user):
    profile = get_employee_profile(user)

    if profile is None or profile.role is None:
        return None

    return profile.role.code


def has_department_access(user, *department_codes):

    if not user.is_authenticated or not user.is_active:
        return False

    if user.is_superuser:
        return True

    role = get_employee_role(user)
    department = get_employee_department(user)

    if role == "MANAGING_DIRECTOR":
        return True

    if department not in VALID_DEPARTMENTS:
        return False

    return department in department_codes


def can_modify_records(user, department_code):

    if not user.is_authenticated or not user.is_active:
        return False

    if user.is_superuser:
        return True

    role = get_employee_role(user)
    department = get_employee_department(user)

    # Auditors and the MD cannot automatically modify
    # departmental operational records.
    if role in {"INTERNAL_AUDITOR", "MANAGING_DIRECTOR"}:
        return False

    # Other employees must belong to the department.
    return department == department_code


def department_required(*department_codes):

    if not department_codes:
        raise ValueError(
            "At least one department code must be supplied."
        )

    def decorator(view_function):

        @login_required
        @wraps(view_function)
        def wrapper(request, *args, **kwargs):

            if not has_department_access(
                request.user,
                *department_codes
            ):
                raise PermissionDenied(
                    "You are not authorised to access this department."
                )

            return view_function(request, *args, **kwargs)

        return wrapper

    return decorator