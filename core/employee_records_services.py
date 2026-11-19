from .models import EmployeeProfile, EmployeeChangeHistory


def employee_snapshot(employee):
    """
    Capture the employee details that should be tracked.
    Passwords and login credentials are deliberately excluded.
    """

    employee.refresh_from_db()
    employee.user.refresh_from_db()

    return {
        "first_name": employee.user.first_name,
        "last_name": employee.user.last_name,
        "email": employee.user.email,
        "site": str(employee.site),
        "department": str(employee.department),
        "role": str(employee.role) if employee.role else "",
        "job_title": employee.job_title,
        "phone": employee.phone,
        "date_employed": (
            employee.date_employed.isoformat()
            if employee.date_employed else ""
        ),
        "reports_to": (
            str(employee.reports_to)
            if employee.reports_to else ""
        ),
        "employment_status": employee.get_employment_status_display(),
    }


def record_employee_changes(employee, old_snapshot, changed_by):
    """
    Save a history record for every employee field that changed.
    """

    new_snapshot = employee_snapshot(employee)

    history_records = []

    for field_name, new_value in new_snapshot.items():
        old_value = old_snapshot.get(field_name, "")

        if old_value != new_value:
            history_records.append(
                EmployeeChangeHistory(
                    employee=employee,
                    changed_by=changed_by,
                    field_name=field_name.replace("_", " ").title(),
                    old_value=str(old_value),
                    new_value=str(new_value),
                )
            )

    if history_records:
        EmployeeChangeHistory.objects.bulk_create(history_records)

    return len(history_records)