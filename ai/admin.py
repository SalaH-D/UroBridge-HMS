from django.contrib import admin

from .models import CKDAssessment


@admin.register(CKDAssessment)
class CKDAssessmentAdmin(admin.ModelAdmin):
    list_display = ("patient", "probability", "risk_level", "created_by", "created_at")
    list_filter = ("risk_level",)