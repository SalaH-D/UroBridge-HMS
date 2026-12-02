from django.contrib import admin

from .models import LabReport, LabTest


@admin.register(LabTest)
class LabTestAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "normal_range", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name",)


@admin.register(LabReport)
class LabReportAdmin(admin.ModelAdmin):
    list_display = ("report_no", "patient", "test", "doctor", "status", "ordered_at", "completed_at")
    list_filter = ("status", "test__category")
    search_fields = ("report_no", "patient__name", "patient__patient_code", "test__name")