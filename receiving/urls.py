from django.urls import path

from . import views

app_name = "receiving"

urlpatterns = [
    path("", views.goods_receipt_list, name="goods_receipt_list"),
    path("create/", views.goods_receipt_create, name="goods_receipt_create"),
    path(
        "<int:receipt_id>/confirm/",
        views.goods_receipt_confirm,
        name="goods_receipt_confirm",
    ),
]









