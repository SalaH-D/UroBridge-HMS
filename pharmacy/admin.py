from django.contrib import admin

from .models import Medicine


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ("name", "form", "unit_price", "stock_quantity", "reorder_level", "expiry_date")
    list_filter = ("form",)
    search_fields = ("name", "manufacturer")