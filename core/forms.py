from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    Company,
    Site,
    Department,
    Role,
    EmployeeProfile,
)

User = get_user_model()


class EmployeeRegistrationForm(forms.Form):
    username = forms.CharField(max_length=150)
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField(required=False)

    password1 = forms.CharField(
        widget=forms.PasswordInput,
        label="Password",
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput,
        label="Confirm password",
    )

    company = forms.ModelChoiceField(
        queryset=Company.objects.filter(is_active=True)
    )
    site = forms.ModelChoiceField(
        queryset=Site.objects.filter(is_active=True)
    )
    department = forms.ModelChoiceField(
        queryset=Department.objects.filter(is_active=True)
    )
    role = forms.ModelChoiceField(
        queryset=Role.objects.filter(is_active=True)
    )

    employee_number = forms.CharField(max_length=40)
    job_title = forms.CharField(max_length=120)
    phone = forms.CharField(max_length=30, required=False)
    date_employed = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    reports_to = forms.ModelChoiceField(
        queryset=EmployeeProfile.objects.filter(
            employment_status=EmployeeProfile.EmploymentStatus.ACTIVE
        ),
        required=False,
        label="Reports to",
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()

        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("This username is already in use.")

        return username

    def clean_employee_number(self):
        return self.cleaned_data["employee_number"].strip()

    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2:
            if password1 != password2:
                self.add_error("password2", "The passwords do not match.")
            else:
                try:
                    validate_password(password1)
                except ValidationError as error:
                    self.add_error("password1", error)

        company = cleaned_data.get("company")
        site = cleaned_data.get("site")
        department = cleaned_data.get("department")
        role = cleaned_data.get("role")
        reports_to = cleaned_data.get("reports_to")
        employee_number = cleaned_data.get("employee_number")

        if company and site and site.company_id != company.id:
            self.add_error("site", "This site belongs to another company.")

        if company and department:
            if department.company_id != company.id:
                self.add_error(
                    "department",
                    "This department belongs to another company.",
                )

        if company and role and role.company_id != company.id:
            self.add_error("role", "This role belongs to another company.")

        if company and employee_number:
            duplicate = EmployeeProfile.objects.filter(
                company=company,
                employee_number=employee_number,
            ).exists()

            if duplicate:
                self.add_error(
                    "employee_number",
                    "This employee number is already in use.",
                )

        if reports_to and company:
            if reports_to.company_id != company.id:
                self.add_error(
                    "reports_to",
                    "The reporting employee must belong to this company.",
                )

        return cleaned_data

    @transaction.atomic
    def create_employee(self, allow_system_admin=False):
        if not self.is_valid():
            raise ValueError("The form must be valid before saving.")

        data = self.cleaned_data
        role = data["role"]

        if role.code == "SYSTEM_ADMIN" and not allow_system_admin:
            raise ValidationError(
                "Only an authorised Django superuser can assign "
                "the System Administrator role."
            )

        user = User.objects.create_user(
            username=data["username"],
            password=data["password1"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            email=data["email"],
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )

        profile = EmployeeProfile(
            user=user,
            company=data["company"],
            site=data["site"],
            department=data["department"],
            role=role,
            employee_number=data["employee_number"],
            job_title=data["job_title"],
            phone=data["phone"],
            date_employed=data["date_employed"],
            reports_to=data["reports_to"],
        )

        profile.full_clean()
        profile.save()

        return profile