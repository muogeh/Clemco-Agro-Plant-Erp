from django import forms
from django.db import transaction

from .models import EmployeeProfile, Site, Department, Role
from .access import get_role_code


class EmployeeManagementForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField(required=False)

    class Meta:
        model = EmployeeProfile

        fields = [
            "site",
            "department",
            "role",
            "job_title",
            "phone",
            "profile_photo",
            "date_employed",
            "reports_to",
            "employment_status",
        ]

        widgets = {
            "date_employed": forms.DateInput(
                attrs={"type": "date"}
            ),
        }

    def __init__(self, *args, request_user, **kwargs):
        super().__init__(*args, **kwargs)

        self.request_user = request_user
        employee = self.instance
        company = employee.company

        self.can_change_roles = (
            request_user.is_superuser
            or get_role_code(request_user) == "SYSTEM_ADMIN"
        )

        self.fields["site"].queryset = Site.objects.filter(
            company=company,
            is_active=True,
        )

        self.fields["department"].queryset = Department.objects.filter(
            company=company,
            is_active=True,
        )

        roles = Role.objects.filter(
            company=company,
            is_active=True,
        )

        # Only a Django superuser can assign the System Administrator role.
        if not request_user.is_superuser:
            roles = roles.exclude(code="SYSTEM_ADMIN")

        self.fields["role"].queryset = roles

        self.fields["reports_to"].queryset = EmployeeProfile.objects.filter(
            company=company,
            employment_status=EmployeeProfile.EmploymentStatus.ACTIVE,
        ).exclude(pk=employee.pk)

        if employee.pk:
            self.fields["first_name"].initial = employee.user.first_name
            self.fields["last_name"].initial = employee.user.last_name
            self.fields["email"].initial = employee.user.email

        # Prevent unauthorised users from changing roles and employment status.
        if not self.can_change_roles:
            self.fields["role"].disabled = True
            self.fields["employment_status"].disabled = True

    def clean(self):
        cleaned_data = super().clean()

        site = cleaned_data.get("site")
        department = cleaned_data.get("department")
        role = cleaned_data.get("role")
        reports_to = cleaned_data.get("reports_to")

        company = self.instance.company

        if site and site.company_id != company.id:
            self.add_error(
                "site",
                "The selected site belongs to another company.",
            )

        if department and department.company_id != company.id:
            self.add_error(
                "department",
                "The selected department belongs to another company.",
            )

        if role and role.company_id != company.id:
            self.add_error(
                "role",
                "The selected role belongs to another company.",
            )

        if reports_to and reports_to.company_id != company.id:
            self.add_error(
                "reports_to",
                "The reporting employee must belong to this company.",
            )

        # Only an authorised Django superuser can assign SYSTEM_ADMIN.
        if (
            role
            and role.code == "SYSTEM_ADMIN"
            and not self.request_user.is_superuser
        ):
            self.add_error(
                "role",
                "Only an authorised Django superuser can assign this role.",
            )

        # Prevent users without role-management permission from changing roles.
        if not self.can_change_roles:
            if role != self.instance.role:
                self.add_error(
                    "role",
                    "You are not authorised to change employee roles.",
                )

            if (
                cleaned_data.get("employment_status")
                != self.instance.employment_status
            ):
                self.add_error(
                    "employment_status",
                    "You are not authorised to change employment status.",
                )

        return cleaned_data

    @transaction.atomic
    def save(self, commit=True):
        if not self.is_valid():
            raise ValueError("The form must be valid before saving.")

        employee = super().save(commit=False)

        employee.user.first_name = self.cleaned_data["first_name"]
        employee.user.last_name = self.cleaned_data["last_name"]
        employee.user.email = self.cleaned_data["email"]

        if commit:
            employee.user.save()
            employee.full_clean()
            employee.save()
            self.save_m2m()

        return employee