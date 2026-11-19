from django.urls import path

from . import views

app_name = "quality"

urlpatterns = [
    path("", views.inspection_list, name="inspection_list"),
    path("create/", views.inspection_create, name="inspection_create"),
    path("<int:inspection_id>/edit/", views.inspection_edit, name="inspection_edit"),
]
