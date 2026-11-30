from django.contrib import admin

from .models import Bill, BillItem, Payment


class BillItemInline(admin.TabularInline):
    model = BillItem
    extra = 0


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ("paid_at",)


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ("bill_no", "patient", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("bill_no", "patient__name", "patient__patient_code")
    inlines = [BillItemInline, PaymentInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("bill", "amount", "method", "paid_at", "received_by")
    list_filter = ("method",)