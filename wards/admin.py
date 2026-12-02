from django.contrib import admin

from .models import Admission, Bed, Ward


class BedInline(admin.TabularInline):
    model = Bed
    extra = 0


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ("name", "ward_type", "floor", "daily_charge")
    inlines = [BedInline]


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    list_display = ("__str__", "ward", "status")
    list_filter = ("ward", "status")


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    list_display = ("admission_no", "patient", "bed", "doctor", "status", "admitted_at", "discharged_at")
    list_filter = ("status", "bed__ward")
    search_fields = ("admission_no", "patient__name", "patient__patient_code")