from django.urls import path

from . import views

urlpatterns = [
    path("", views.report_center, name="report_center"),
    path("<str:key>/export/", views.report_export, name="report_export"),
]