from django.urls import path

from . import views

urlpatterns = [
    path("", views.medicine_list, name="medicine_list"),
    path("new/", views.medicine_create, name="medicine_create"),
    path("<int:pk>/edit/", views.medicine_update, name="medicine_update"),
    path("stock-in/", views.stock_in_list, name="stock_in_list"),
    path("stock-in/new/", views.stock_in_create, name="stock_in_create"),
    path("dispense/", views.dispense_list, name="dispense_list"),
    path("dispense/<int:pk>/", views.dispense_create, name="dispense_create"),
    path("forecast/", views.stock_forecast, name="stock_forecast"),
]