from django.urls import path
from . import views
from . import employee_management_views as employee_views
from . import employee_records_views as records_views
from . import employment_history_views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.login_page, name="login"),
    path("dashboard/", views.dashboard, name="dashboard"),
    

    path(
        "employees/register/",
        views.employee_registration,
        name="employee_registration",
    ),
    path(
        "employees/",
        employee_views.employee_list,
        name="employee_list",
    ),
    path(
        "employees/<int:employee_id>/",
        employee_views.employee_detail,
        name="employee_detail",
    ),
    path(
        "employees/<int:employee_id>/edit/",
        employee_views.employee_edit,
        name="employee_edit",
    ),
    path(
        "employees/<int:employee_id>/history/",
        employee_views.employee_history,
        name="employee_history",
    ),
    path(
        "organisational-chart/",
        records_views.organisational_chart,
        name="organisational_chart",
    ),
    path(
    "employees/<int:employee_id>/employment-history/",
    employment_history_views.employment_history_list,
    name="employment_history_list",
    ),

    path(
    "employees/<int:employee_id>/employment-history/add/",
    employment_history_views.employment_history_add,
    name="employment_history_add",
    ),

    path("logout/", views.logout_page, name="logout"),
]