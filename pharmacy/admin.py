from django.contrib import admin

from .models import Medicine, StockIn


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ("name", "form", "unit_price", "stock_quantity", "reorder_level", "expiry_date")
    list_filter = ("form",)
    search_fields = ("name", "manufacturer")


@admin.register(StockIn)
class StockInAdmin(admin.ModelAdmin):
    list_display = ("medicine", "quantity", "batch_no", "supplier", "expiry_date", "received_at", "received_by")
    search_fields = ("medicine__name", "batch_no", "supplier")
    readonly_fields = ("received_at",)