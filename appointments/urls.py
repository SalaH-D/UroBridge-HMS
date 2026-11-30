from django.urls import path

from . import views

urlpatterns = [
    path("", views.appointment_list, name="appointment_list"),
    path("new/", views.appointment_create, name="appointment_create"),
    path("<int:pk>/status/<str:status>/", views.appointment_status, name="appointment_status"),
    path("<int:pk>/prescribe/", views.prescription_create, name="prescription_create"),
    path("prescription/<int:pk>/", views.prescription_detail, name="prescription_detail"),
]