from django.urls import path
from . import views

app_name = "inventory"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    path("categories/", views.category_list, name="category_list"),
    path("categories/add/", views.category_add, name="category_add"),

    path("products/", views.product_list, name="product_list"),
    path("products/add/", views.product_add, name="product_add"),

    path("balances/", views.stock_balances, name="stock_balances"),
    path("receive/", views.stock_receipt, name="stock_receipt"),
    path("issue/", views.stock_issue, name="stock_issue"),
    path("transfer/", views.stock_transfer, name="stock_transfer"),

    path("movements/", views.movement_history, name="movement_history"),
]