from django.urls import path

from . import views

app_name = "weighbridge"

urlpatterns = [
    path("", views.ticket_list, name="ticket_list"),
    path("create/", views.ticket_create, name="ticket_create"),
]
