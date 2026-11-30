from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum

from appointments.models import Appointment
from patients.models import Patient


class Bill(models.Model):
    class Status(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PARTIAL = "PARTIAL", "Partially Paid"
        PAID = "PAID", "Paid"

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="bills")
    appointment = models.OneToOneField(
        Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name="bill"
    )
    bill_no = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UNPAID)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.bill_no:
            self.bill_no = f"BILL-{self.pk:05d}"
            super().save(update_fields=["bill_no"])

    @property
    def subtotal(self):
        return self.items.aggregate(s=Sum("amount"))["s"] or Decimal("0")

    @property
    def total(self):
        return max(self.subtotal - self.discount, Decimal("0"))

    @property
    def paid(self):
        return self.payments.aggregate(s=Sum("amount"))["s"] or Decimal("0")

    @property
    def due(self):
        return max(self.total - self.paid, Decimal("0"))

    def refresh_status(self):
        total, paid = self.total, self.paid
        if total > 0 and paid >= total:
            self.status = self.Status.PAID
        elif paid > 0:
            self.status = self.Status.PARTIAL
        else:
            self.status = self.Status.UNPAID
        self.save(update_fields=["status"])

    def __str__(self):
        return f"{self.bill_no} - {self.patient.name}"


class BillItem(models.Model):
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.description} - {self.amount}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        BKASH = "BKASH", "bKash"
        NAGAD = "NAGAD", "Nagad"
        CARD = "CARD", "Card"
        BANK = "BANK", "Bank Transfer"

    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.CASH)
    paid_at = models.DateTimeField(auto_now_add=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ["-paid_at"]

    def __str__(self):
        return f"{self.bill.bill_no} - {self.amount} ({self.get_method_display()})"