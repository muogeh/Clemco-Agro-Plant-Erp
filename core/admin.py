from django.contrib import admin

from .models import (
    Company,
    Site,
    Department,
    Warehouse,
    Role,
    EmployeeProfile,
    EmployeeEmploymentHistory,
    EmployeeChangeHistory,
)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "country", "currency", "is_active")
    search_fields = ("name", "registration_number")
    list_filter = ("country", "is_active")


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = (
        "name", "code", "company", "site_type",
        "city", "state", "is_active",
    )
    list_filter = ("company", "site_type", "state", "is_active")
    search_fields = ("name", "code", "city")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "company", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "code")


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "site", "is_active")
    list_filter = ("site", "is_active")
    search_fields = ("name", "code")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "company", "is_active")
    list_filter = ("company", "is_active")
    search_fields = ("name", "code")


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = (
        "employee_number",
        "user",
        "job_title",
        "company",
        "site",
        "department",
        "role",
        "employment_status",
    )

    list_filter = (
        "company",
        "site",
        "department",
        "role",
        "employment_status",
    )

    search_fields = (
        "employee_number",
        "user__username",
        "user__first_name",
        "user__last_name",
        "job_title",
    )

    autocomplete_fields = ("user", "reports_to", "role")
    readonly_fields = ("created_at", "updated_at")

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(EmployeeEmploymentHistory)
class EmployeeEmploymentHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "event_type",
        "effective_date",
        "previous_job_title",
        "new_job_title",
        "recorded_by",
    )

    list_filter = ("event_type", "effective_date")
    search_fields = (
        "employee__employee_number",
        "employee__user__first_name",
        "employee__user__last_name",
        "reference_number",
    )

    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "effective_date"


@admin.register(EmployeeChangeHistory)
class EmployeeChangeHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "field_name",
        "changed_by",
        "created_at",
    )

    list_filter = ("field_name", "created_at")
    search_fields = (
        "employee__employee_number",
        "employee__user__first_name",
        "employee__user__last_name",
        "field_name",
    )

    readonly_fields = (
        "employee",
        "changed_by",
        "field_name",
        "old_value",
        "new_value",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False