from django import forms

from .models import (
    EmployeeEmploymentHistory,
    Department,
    Site,
    Role,
)


class EmployeeEmploymentHistoryForm(forms.ModelForm):

    class Meta:
        model = EmployeeEmploymentHistory

        fields = [
            "event_type",
            "effective_date",
            "previous_job_title",
            "new_job_title",
            "previous_department",
            "new_department",
            "previous_site",
            "new_site",
            "previous_role",
            "new_role",
            "salary_grade",
            "reference_number",
            "notes",
        ]

        widgets = {
            "effective_date": forms.DateInput(
                attrs={"type": "date"}
            ),
            "notes": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Enter the details of this employment event.",
                }
            ),
        }

    def __init__(self, *args, employee, **kwargs):
        super().__init__(*args, **kwargs)

        self.employee = employee
        company = employee.company

        self.fields["previous_department"].queryset = (
            Department.objects.filter(
                company=company,
                is_active=True,
            )
        )

        self.fields["new_department"].queryset = (
            Department.objects.filter(
                company=company,
                is_active=True,
            )
        )

        self.fields["previous_site"].queryset = (
            Site.objects.filter(
                company=company,
                is_active=True,
            )
        )

        self.fields["new_site"].queryset = (
            Site.objects.filter(
                company=company,
                is_active=True,
            )
        )

        self.fields["previous_role"].queryset = (
            Role.objects.filter(
                company=company,
                is_active=True,
            )
        )

        self.fields["new_role"].queryset = (
            Role.objects.filter(
                company=company,
                is_active=True,
            )
        )

    def clean(self):
        cleaned_data = super().clean()

        event_type = cleaned_data.get("event_type")
        new_job_title = cleaned_data.get("new_job_title")
        new_department = cleaned_data.get("new_department")
        new_site = cleaned_data.get("new_site")
        new_role = cleaned_data.get("new_role")

        if event_type == "PROMOTION" and not new_job_title:
            self.add_error(
                "new_job_title",
                "Enter the employee's new job title for a promotion.",
            )

        if event_type == "TRANSFER":
            if not new_department and not new_site:
                self.add_error(
                    "new_department",
                    "A transfer must specify a new department or site.",
                )

        if event_type == "APPOINTMENT" and not new_job_title:
            self.add_error(
                "new_job_title",
                "Enter the employee's appointment job title.",
            )

        return cleaned_data