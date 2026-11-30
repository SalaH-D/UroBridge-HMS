from django.urls import path

from . import views

urlpatterns = [
    path("", views.bill_list, name="bill_list"),
    path("<int:pk>/", views.bill_detail, name="bill_detail"),
    path("<int:pk>/receipt/", views.bill_receipt, name="bill_receipt"),
    path("from-appointment/<int:pk>/", views.bill_from_appointment, name="bill_from_appointment"),
]