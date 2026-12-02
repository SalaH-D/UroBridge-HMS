from django.urls import path

from . import views

urlpatterns = [
    path("symptom-checker/", views.symptom_checker, name="symptom_checker"),
    path("ckd-risk/", views.ckd_risk, name="ckd_risk"),
]