from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST

from django.urls import reverse

from .access import can_access_department, get_role_code, get_employee_profile
from .models import Company, Department
from .forms import EmployeeRegistrationForm


def home(request):
    return HttpResponse(
        "<h1>Clemco Agro-Plant Limited</h1>"
        "<p>Welcome to Clemco Agro-Plant Limited.</p>"
    )


def login_page(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(
            request,
            username=username,
            password=password,
        )

        if user is not None:
            login(request, user)
            return redirect("/dashboard/")

        return render(
            request,
            "core/login.html",
            {"error": "Invalid username or password."},
        )

    return render(request, "core/login.html")


@login_required
def dashboard(request):
    role_code = get_role_code(request.user)
    employee_profile = get_employee_profile(request.user)

    can_view_employees = (
        request.user.is_superuser
        or employee_profile is not None
    )

    can_register_employees = (
        request.user.is_active
        and (
            request.user.is_superuser
            or role_code == "SYSTEM_ADMIN"
        )
    )

    # Links to the modules that already have pages. A link is shown only
    # when the user may at least read that department.
    company = None
    if request.user.is_superuser:
        company = Company.objects.filter(is_active=True).order_by("pk").first()
    elif employee_profile is not None:
        company = employee_profile.company

    module_links = {}

    if company is not None:
        def can_open(department_code):
            department = Department.objects.filter(
                company=company,
                code=department_code,
                is_active=True,
            ).first()
            return bool(department) and can_access_department(
                request.user, department
            )

        suffix = f"?company={company.pk}"

        if can_open("INVENTORY"):
            module_links["inventory"] = reverse("inventory:dashboard") + suffix
            module_links["receiving"] = (
                reverse("receiving:goods_receipt_list") + suffix
            )

        if can_open("QUALITY"):
            module_links["quality"] = (
                reverse("quality:inspection_list") + suffix
            )

        if can_open("WEIGHBRIDGE"):
            module_links["weighbridge"] = (
                reverse("weighbridge:ticket_list") + suffix
            )

        if can_open("PROC_LOG"):
            module_links["procurement"] = (
                reverse("procurement:order_list") + suffix
            )
            module_links["suppliers"] = (
                reverse("procurement:supplier_list") + suffix
            )

    return render(
        request,
        "core/dashboard.html",
        {
            "module_links": module_links,
            "role_code": role_code,
            "can_view_employees": can_view_employees,
            "can_register_employees": can_register_employees,
            "can_access_admin": (
                request.user.is_active and request.user.is_staff
            ),
        },
    )

@login_required
def employee_registration(request):
    role_code = get_role_code(request.user)

    authorised = (
        request.user.is_superuser and request.user.is_active
    ) or (
        request.user.is_active and role_code == "SYSTEM_ADMIN"
    )

    if not authorised:
        return HttpResponseForbidden(
            "You are not authorised to register employees."
        )

    if request.method == "POST":
        form = EmployeeRegistrationForm(request.POST)

        if form.is_valid():
            try:
                form.create_employee(
                    allow_system_admin=request.user.is_superuser
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(
                    request,
                    "Employee account and profile created successfully.",
                )
                return redirect("employee_registration")
    else:
        form = EmployeeRegistrationForm()

    return render(
        request,
        "core/employee_registration.html",
        {"form": form},
    )


@require_POST
@login_required
def logout_page(request):
    logout(request)
    return redirect("/login/")