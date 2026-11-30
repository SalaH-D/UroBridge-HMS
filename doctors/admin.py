from django.contrib import admin
from .models import Department, Doctor, Staff


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("name", "specialization", "department", "phone", "consultation_fee")
    list_filter = ("department",)
    search_fields = ("name", "specialization")


@admin.register(Staff)
class StaffAdmin(admin.ModelAdmin):
    list_display = ("name", "role", "department", "phone")
    list_filter = ("role", "department")
    search_fields = ("name",)