from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum
from django.shortcuts import render, redirect, get_object_or_404

from core.access import get_employee_profile, can_access_department
from core.models import Department

from .models import ProductCategory, Product, StockBalance, StockMovement
from .forms import (
    ProductCategoryForm,
    ProductForm,
    StockReceiptForm,
    StockIssueForm,
    StockTransferForm,
)
from .services import receive_stock, issue_stock, transfer_stock


def inventory_access(user, write=False):
    if user.is_superuser and user.is_active:
        return None

    profile = get_employee_profile(user)

    if not profile:
        raise PermissionDenied("You do not have access to this system.")

    department = Department.objects.filter(
        company=profile.company,
        code="INVENTORY",
        is_active=True,
    ).first()

    if not department or not can_access_department(
        user,
        department,
        write=write,
    ):
        raise PermissionDenied(
            "You are not authorised to access this inventory operation."
        )

    return profile.company


@login_required
def dashboard(request):
    company = inventory_access(request.user)

    if company is None:
        company_id = request.GET.get("company")
        if company_id:
            from core.models import Company
            company = get_object_or_404(
                Company,
                pk=company_id,
                is_active=True,
            )
        else:
            from core.models import Company
            company = Company.objects.filter(is_active=True).first()

    if not company:
        raise PermissionDenied("No active company is available.")

    products = Product.objects.filter(company=company)
    balances = StockBalance.objects.filter(product__company=company)

    context = {
        "company": company,
        "product_count": products.count(),
        "category_count": ProductCategory.objects.filter(
            company=company
        ).count(),
        "total_stock": balances.aggregate(
            total=Sum("quantity")
        )["total"] or 0,
        "low_stock": balances.filter(
            quantity__lte=0
        ).count(),
        "recent_movements": StockMovement.objects.filter(
            product__company=company
        ).select_related(
            "product",
            "source_warehouse",
            "destination_warehouse",
            "created_by",
        )[:10],
    }

    return render(request, "inventory/dashboard.html", context)


@login_required
def category_list(request):
    company = inventory_access(request.user)

    if company is None:
        from core.models import Company
        company = get_object_or_404(
            Company,
            pk=request.GET.get("company"),
        )

    categories = ProductCategory.objects.filter(company=company)

    return render(request, "inventory/category_list.html", {
        "categories": categories,
    })


@login_required
def category_add(request):
    company = inventory_access(request.user, write=True)

    if company is None:
        raise PermissionDenied("Select an authorised company.")

    form = ProductCategoryForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        category = form.save(commit=False)
        category.company = company

        try:
            category.full_clean()
            category.save()
            messages.success(request, "Product category created successfully.")
            return redirect("inventory:category_list")
        except ValidationError as error:
            form.add_error(None, error)

    return render(request, "inventory/form.html", {
        "form": form,
        "title": "Register Product Category",
    })


@login_required
def product_list(request):
    company = inventory_access(request.user)

    if company is None:
        from core.models import Company
        company = get_object_or_404(
            Company,
            pk=request.GET.get("company"),
        )

    products = Product.objects.filter(
        company=company
    ).select_related("category")

    return render(request, "inventory/product_list.html", {
        "products": products,
    })


@login_required
def product_add(request):
    company = inventory_access(request.user, write=True)

    if company is None:
        raise PermissionDenied("Select an authorised company.")

    form = ProductForm(
        request.POST or None,
        company=company,
    )

    if request.method == "POST" and form.is_valid():
        try:
            form.save()
            messages.success(request, "Product registered successfully.")
            return redirect("inventory:product_list")
        except ValidationError as error:
            form.add_error(None, error)

    return render(request, "inventory/form.html", {
        "form": form,
        "title": "Register Product",
    })


@login_required
def stock_balances(request):
    company = inventory_access(request.user)

    if company is None:
        from core.models import Company
        company = get_object_or_404(
            Company,
            pk=request.GET.get("company"),
        )

    balances = StockBalance.objects.filter(
        product__company=company
    ).select_related("product", "warehouse")

    return render(request, "inventory/stock_balances.html", {
        "balances": balances,
    })


@login_required
def stock_receipt(request):
    company = inventory_access(request.user, write=True)

    if company is None:
        raise PermissionDenied("Select an authorised company.")

    form = StockReceiptForm(
        request.POST or None,
        company=company,
    )

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data

        try:
            receive_stock(
                data["product"],
                data["warehouse"],
                data["quantity"],
                data["unit_cost"],
                data["reference_number"],
                request.user,
                data["description"],
            )
            messages.success(request, "Stock received successfully.")
            return redirect("inventory:stock_balances")
        except ValidationError as error:
            form.add_error(None, error)

    return render(request, "inventory/form.html", {
        "form": form,
        "title": "Receive Stock",
    })


@login_required
def stock_issue(request):
    company = inventory_access(request.user, write=True)

    if company is None:
        raise PermissionDenied("Select an authorised company.")

    form = StockIssueForm(
        request.POST or None,
        company=company,
    )

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data

        try:
            issue_stock(
                data["product"],
                data["warehouse"],
                data["quantity"],
                data["unit_cost"],
                data["reference_number"],
                request.user,
                data["description"],
            )
            messages.success(request, "Stock issued successfully.")
            return redirect("inventory:stock_balances")
        except ValidationError as error:
            form.add_error(None, error)

    return render(request, "inventory/form.html", {
        "form": form,
        "title": "Issue Stock",
    })


@login_required
def stock_transfer(request):
    company = inventory_access(request.user, write=True)

    if company is None:
        raise PermissionDenied("Select an authorised company.")

    form = StockTransferForm(
        request.POST or None,
        company=company,
    )

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data

        try:
            transfer_stock(
                data["product"],
                data["source_warehouse"],
                data["destination_warehouse"],
                data["quantity"],
                data["reference_number"],
                request.user,
                data["description"],
            )
            messages.success(request, "Stock transferred successfully.")
            return redirect("inventory:stock_balances")
        except ValidationError as error:
            form.add_error(None, error)

    return render(request, "inventory/form.html", {
        "form": form,
        "title": "Transfer Stock",
    })


@login_required
def movement_history(request):
    company = inventory_access(request.user)

    if company is None:
        from core.models import Company
        company = get_object_or_404(
            Company,
            pk=request.GET.get("company"),
        )

    movements = StockMovement.objects.filter(
        product__company=company
    ).select_related(
        "product",
        "source_warehouse",
        "destination_warehouse",
        "created_by",
    )

    return render(request, "inventory/movement_history.html", {
        "movements": movements,
    })