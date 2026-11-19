"""
Central access-control rules for Clemco Agro-Plant ERP.

All departmental access checks should use these functions.
"""

from .models import EmployeeProfile


SYSTEM_ADMIN = "SYSTEM_ADMIN"
MANAGING_DIRECTOR = "MANAGING_DIRECTOR"
HR_MANAGER = "HR_MANAGER"
DEPARTMENT_MANAGER = "DEPARTMENT_MANAGER"
SUPERVISOR = "SUPERVISOR"
STAFF = "STAFF"
FINANCE_MANAGER = "FINANCE_MANAGER"
INTERNAL_AUDITOR = "INTERNAL_AUDITOR"
WAREHOUSE_OFFICER = "WAREHOUSE_OFFICER"
QC_OFFICER = "QC_OFFICER"
WEIGHBRIDGE_OFFICER = "WEIGHBRIDGE_OFFICER"


OPERATIONAL_WRITE_ROLES = {
    SUPERVISOR,
    STAFF,
    FINANCE_MANAGER,
    WAREHOUSE_OFFICER,
    QC_OFFICER,
    WEIGHBRIDGE_OFFICER,
}


def get_employee_profile(user):
    """Return a valid, active employee profile, or None."""

    if not user or not user.is_authenticated or not user.is_active:
        return None

    try:
        profile = (
            EmployeeProfile.objects
            .select_related("company", "site", "department", "role")
            .get(user=user)
        )
    except EmployeeProfile.DoesNotExist:
        return None

    if profile.employment_status != "ACTIVE":
        return None

    if not profile.company or not profile.company.is_active:
        return None

    if not profile.site or not profile.site.is_active:
        return None

    if not profile.department or not profile.department.is_active:
        return None

    # Prevent an employee from being assigned to another company's site
    # or department.
    if profile.site.company_id != profile.company_id:
        return None

    if profile.department.company_id != profile.company_id:
        return None

    if profile.role:
        if not profile.role.is_active:
            return None

        if profile.role.company_id != profile.company_id:
            return None

    return profile


def get_role_code(user):
    """Return the employee's assigned role code."""

    profile = get_employee_profile(user)

    if not profile or not profile.role:
        return None

    return profile.role.code


def has_erp_access(user):
    """Check whether a user has valid ERP access."""

    if not user or not user.is_authenticated or not user.is_active:
        return False

    if user.is_superuser:
        return True

    return get_employee_profile(user) is not None


def can_access_department(user, department, write=False):
    """
    Check departmental access.

    Superusers:
        Full access.

    Managing Directors:
        Company-wide visibility, but no automatic operational write access.

    System Administrators:
        Company-wide visibility, but operational writes require explicit
        Django permissions or superuser authority.

    Internal Auditors and HR Managers:
        Read-only departmental access across their company.

    Department Managers:
        Access to their own department.

    Other employees:
        Access to their own department, with writes limited to approved roles.
    """

    if not user or not user.is_authenticated or not user.is_active:
        return False

    if user.is_superuser:
        return True

    profile = get_employee_profile(user)

    if not profile or not department:
        return False

    if not department.is_active:
        return False

    if profile.company_id != department.company_id:
        return False

    role_code = get_role_code(user)

    # Company-wide visibility does not automatically mean
    # company-wide operational authority.
    if role_code in {SYSTEM_ADMIN, MANAGING_DIRECTOR}:
        return not write

    if role_code in {INTERNAL_AUDITOR, HR_MANAGER}:
        return not write

    # Ordinary employees must remain within their own department.
    if profile.department_id != department.id:
        return False

    if not write:
        return True

    if role_code == DEPARTMENT_MANAGER:
        return True

    return role_code in OPERATIONAL_WRITE_ROLES


def can_manage_employee(user, employee):
    """
    Check permission to manage basic employee information.

    This does not authorise changes to Django superuser status,
    staff status, passwords or administrator privileges.
    """

    if not user or not user.is_authenticated or not user.is_active:
        return False

    if not employee:
        return False

    if user.is_superuser:
        return True

    profile = get_employee_profile(user)

    if not profile:
        return False

    if profile.company_id != employee.company_id:
        return False

    role_code = get_role_code(user)

    if role_code in {SYSTEM_ADMIN, HR_MANAGER, MANAGING_DIRECTOR}:
        return True

    if role_code == DEPARTMENT_MANAGER:
        return profile.department_id == employee.department_id

    return False
