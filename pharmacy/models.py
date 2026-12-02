from datetime import timedelta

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