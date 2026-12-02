from django.urls import path

from . import views

urlpatterns = [
    path("", views.bed_board, name="bed_board"),
    path("admit/", views.admission_create, name="admission_create"),
    path("admissions/", views.admission_list, name="admission_list"),
    path("admissions/<int:pk>/", views.admission_detail, name="admission_detail"),
    path("admissions/<int:pk>/discharge/", views.admission_discharge, name="admission_discharge"),
    path("admissions/<int:pk>/summary/", views.discharge_summary, name="discharge_summary"),
]