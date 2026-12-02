from django.urls import path

from . import views

urlpatterns = [
    path("", views.lab_list, name="lab_list"),
    path("order/", views.lab_order_create, name="lab_order_create"),
    path("<int:pk>/collect/", views.lab_collect, name="lab_collect"),
    path("<int:pk>/result/", views.lab_result, name="lab_result"),
    path("<int:pk>/report/", views.lab_report_view, name="lab_report_view"),
]