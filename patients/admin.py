from django.contrib import admin
from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("patient_code", "name", "gender", "age", "phone", "blood_group")
    list_filter = ("gender", "blood_group")
    search_fields = ("patient_code", "name", "phone")
    readonly_fields = ("patient_code", "created_at")