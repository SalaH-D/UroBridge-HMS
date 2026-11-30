from django.contrib import admin

from .models import Appointment, Prescription, PrescriptionItem


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("token_no", "patient", "doctor", "appointment_date", "time_slot", "status")
    list_filter = ("status", "doctor", "appointment_date")
    search_fields = ("patient__name", "patient__patient_code", "doctor__name")


class PrescriptionItemInline(admin.TabularInline):
    model = PrescriptionItem
    extra = 0


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ("appointment", "follow_up_date", "created_at")
    search_fields = ("appointment__patient__name", "appointment__patient__patient_code")
    inlines = [PrescriptionItemInline]