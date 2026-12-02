from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Medicine(models.Model):
    class Form(models.TextChoices):
        TABLET = "TABLET", "Tablet"
        CAPSULE = "CAPSULE", "Capsule"
        SYRUP = "SYRUP", "Syrup / Solution"
        INJECTION = "INJECTION", "Injection"
        CREAM = "CREAM", "Cream / Gel"
        OTHER = "OTHER", "Other"

    name = models.CharField(max_length=150, unique=True)
    form = models.CharField(max_length=10, choices=Form.choices, default=Form.TABLET)
    manufacturer = models.CharField(max_length=100, blank=True)
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    stock_quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=20, help_text="Show a low-stock alert at or below this quantity.")
    expiry_date = models.DateField()

    class Meta:
        ordering = ["name"]

    @property
    def is_expired(self):
        return self.expiry_date < timezone.localdate()

    @property
    def expires_soon(self):
        today = timezone.localdate()
        return today <= self.expiry_date <= today + timedelta(days=30)

    @property
    def is_low_stock(self):
        return self.stock_quantity <= self.reorder_level

    @property
    def stock_value(self):
        return self.unit_price * self.stock_quantity

    def __str__(self):
        return f"{self.name} ({self.get_form_display()})"


class StockIn(models.Model):
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT, related_name="stock_entries")
    quantity = models.PositiveIntegerField()
    batch_no = models.CharField("Batch no.", max_length=50)
    supplier = models.CharField(max_length=150, blank=True)
    unit_cost = models.DecimalField("Purchase price per unit (Tk)", max_digits=8, decimal_places=2, null=True, blank=True)
    expiry_date = models.DateField("Batch expiry date")
    received_at = models.DateTimeField(auto_now_add=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = "Stock in entry"
        verbose_name_plural = "Stock in entries"

    @property
    def total_cost(self):
        return (self.unit_cost or 0) * self.quantity

    def __str__(self):
        return f"{self.medicine.name} +{self.quantity} (Batch {self.batch_no})"


class Dispense(models.Model):
    prescription = models.ForeignKey(
        "appointments.Prescription", on_delete=models.PROTECT, null=True, blank=True, related_name="dispenses"
    )
    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="dispenses")
    bill = models.ForeignKey("billing.Bill", on_delete=models.SET_NULL, null=True, blank=True, related_name="dispenses")
    dispensed_at = models.DateTimeField(auto_now_add=True)
    dispensed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["-dispensed_at"]

    @property
    def total(self):
        return sum((item.line_total for item in self.items.all()), 0)

    def __str__(self):
        return f"Dispense #{self.pk} - {self.patient.name}"


class DispenseItem(models.Model):
    dispense = models.ForeignKey(Dispense, on_delete=models.CASCADE, related_name="items")
    medicine = models.ForeignKey(Medicine, on_delete=models.PROTECT, related_name="dispensed_items")
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    def __str__(self):
        return f"{self.medicine.name} x {self.quantity}"