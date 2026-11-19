from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class TimeStampedModel(models.Model):
    """
    Adds creation and modification timestamps
    to important business records.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Company(TimeStampedModel):
    """
    Represents a registered company using the ERP.
    The structure can support additional companies later.
    """

    name = models.CharField(max_length=200, unique=True)
    registration_number = models.CharField(max_length=100, blank=True)
    tax_identification_number = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.TextField(blank=True)
    country = models.CharField(max_length=100, default="Nigeria")
    currency = models.CharField(max_length=3, default="NGN")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Companies"

    def __str__(self):
        return self.name


class Site(TimeStampedModel):
    """
    Represents a head office, factory or company branch.
    """

    class SiteType(models.TextChoices):
        HEAD_OFFICE = "HEAD_OFFICE", "Head Office"
        FACTORY = "FACTORY", "Factory"
        BRANCH = "BRANCH", "Branch"

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="sites",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30)
    site_type = models.CharField(
        max_length=20,
        choices=SiteType.choices,
        default=SiteType.FACTORY,
    )
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="Nigeria")
    phone = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="unique_site_code_per_company",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Department(TimeStampedModel):
    """
    Defines the departments belonging to a company.
    Departments can serve multiple company locations.
    """

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="departments",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="unique_department_code_per_company",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class Warehouse(TimeStampedModel):
    """
    Represents a physical warehouse at a company site.
    """

    site = models.ForeignKey(
        Site,
        on_delete=models.PROTECT,
        related_name="warehouses",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["site", "code"],
                name="unique_warehouse_code_per_site",
            )
        ]

    def __str__(self):
        return f"{self.name} - {self.site.name}"


class Role(TimeStampedModel):
    """
    Defines an employee's business role within a company.
    Roles are separate from Django administrator permissions.
    """

    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="roles",
    )
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=40)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "code"],
                name="unique_role_code_per_company",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.code})"


class EmployeeProfile(TimeStampedModel):
    """
    Connects an existing Django login account
    to the company's employee records.
    """

    profile_photo = models.ImageField(
    upload_to="employee_photos/",
    blank=True,
    null=True,
)

    class EmploymentStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ON_LEAVE = "ON_LEAVE", "On Leave"
        SUSPENDED = "SUSPENDED", "Suspended"
        TERMINATED = "TERMINATED", "Terminated"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="employee_profile",
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        related_name="employees",
    )
    site = models.ForeignKey(
        Site,
        on_delete=models.PROTECT,
        related_name="employees",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="employees",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="employees",
        null=True,
        blank=True,
    )
    employee_number = models.CharField(max_length=40)
    job_title = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    employment_status = models.CharField(
        max_length=15,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE,
    )
    date_employed = models.DateField(null=True, blank=True)
    reports_to = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_reports",
    )

    class Meta:
        ordering = ["employee_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "employee_number"],
                name="unique_employee_number_per_company",
            )
        ]

    def clean(self):
        """
        Prevents an employee from being assigned
        to a department or site belonging to another company.
        """

        errors = {}

        if self.site_id and self.company_id:
            if self.site.company_id != self.company_id:
                errors["site"] = (
                    "The selected site does not belong to this company."
                )

        if self.department_id and self.company_id:
            if self.department.company_id != self.company_id:
                errors["department"] = (
                    "The selected department does not belong to this company."
                )

        if self.role_id and self.company_id:
            if self.role.company_id != self.company_id:
                errors["role"] = (
                    "The selected role does not belong to this company."
                )

        if self.reports_to_id:
            manager = self.reports_to

            if manager.company_id != self.company_id:
                errors["reports_to"] = (
                    "The reporting employee must belong to the same company."
                )

            if self.pk and manager.pk == self.pk:
                errors["reports_to"] = (
                    "An employee cannot report to themselves."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.employee_number} - {self.user.get_username()}"


class EmployeeEmploymentHistory(TimeStampedModel):
    """
    Records important employment events for an employee.
    """

    class EventType(models.TextChoices):
        APPOINTMENT = "APPOINTMENT", "Appointment"
        PROMOTION = "PROMOTION", "Promotion"
        TRANSFER = "TRANSFER", "Department or Site Transfer"
        JOB_CHANGE = "JOB_CHANGE", "Job Title Change"
        SALARY_GRADE = "SALARY_GRADE", "Salary Grade Change"
        DISCIPLINARY = "DISCIPLINARY", "Disciplinary Action"
        REINSTATEMENT = "REINSTATEMENT", "Reinstatement"
        OTHER = "OTHER", "Other"

    employee = models.ForeignKey(
        EmployeeProfile,
        on_delete=models.PROTECT,
        related_name="employment_history",
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
    )

    effective_date = models.DateField()

    previous_job_title = models.CharField(
        max_length=150,
        blank=True,
    )

    new_job_title = models.CharField(
        max_length=150,
        blank=True,
    )

    previous_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="previous_employment_events",
        null=True,
        blank=True,
    )

    new_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="new_employment_events",
        null=True,
        blank=True,
    )

    previous_site = models.ForeignKey(
        Site,
        on_delete=models.PROTECT,
        related_name="previous_employment_events",
        null=True,
        blank=True,
    )

    new_site = models.ForeignKey(
        Site,
        on_delete=models.PROTECT,
        related_name="new_employment_events",
        null=True,
        blank=True,
    )

    previous_role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="previous_employment_events",
        null=True,
        blank=True,
    )

    new_role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="new_employment_events",
        null=True,
        blank=True,
    )

    salary_grade = models.CharField(
        max_length=50,
        blank=True,
    )

    reference_number = models.CharField(
        max_length=100,
        blank=True,
    )

    notes = models.TextField(blank=True)

    recorded_by = models.ForeignKey(
        "auth.User",
        on_delete=models.PROTECT,
        related_name="employment_events_recorded",
    )

    class Meta:
        ordering = ["-effective_date", "-created_at"]
        verbose_name = "Employee Employment History"
        verbose_name_plural = "Employee Employment Histories"

    def __str__(self):
        return (
            f"{self.employee} - "
            f"{self.get_event_type_display()} - "
            f"{self.effective_date}"
        )

    def clean(self):
        from django.core.exceptions import ValidationError

        company_id = self.employee.company_id

        for field_name in [
            "previous_department",
            "new_department",
        ]:
            department = getattr(self, field_name)
            if department and department.company_id != company_id:
                raise ValidationError({
                    field_name: "The department must belong to the employee's company."
                })

        for field_name in ["previous_site", "new_site"]:
            site = getattr(self, field_name)
            if site and site.company_id != company_id:
                raise ValidationError({
                    field_name: "The site must belong to the employee's company."
                })

        for field_name in ["previous_role", "new_role"]:
            role = getattr(self, field_name)
            if role and role.company_id != company_id:
                raise ValidationError({
                    field_name: "The role must belong to the employee's company."
                })


class EmployeeChangeHistory(TimeStampedModel):
    """
    Records changes made to employee information.
    """

    employee = models.ForeignKey(
        EmployeeProfile,
        on_delete=models.PROTECT,
        related_name="change_history",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="employee_changes_made",
    )
    field_name = models.CharField(max_length=100)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Employee Change History"
        verbose_name_plural = "Employee Change Histories"
        indexes = [
            models.Index(
                fields=["employee", "-created_at"],
                name="emp_hist_emp_date_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.employee.employee_number} - "
            f"{self.field_name} - {self.created_at}"
        )