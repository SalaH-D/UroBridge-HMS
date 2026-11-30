from django.conf import settings
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class Doctor(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="doctor_profile",
    )
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="doctors")
    name = models.CharField(max_length=100)
    specialization = models.CharField(max_length=100)
    phone = models.CharField(max_length=20)
    consultation_fee = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return f"{self.name} ({self.specialization})"


class Staff(models.Model):
    class Role(models.TextChoices):
        NURSE = "NURSE", "Nurse"
        RECEPTIONIST = "RECEPTIONIST", "Receptionist"
        PHARMACIST = "PHARMACIST", "Pharmacist"
        LAB_TECH = "LAB_TECH", "Lab Technician"
        ACCOUNTANT = "ACCOUNTANT", "Accountant"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="staff_profile",
    )
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="staff")
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=20, choices=Role.choices)
    phone = models.CharField(max_length=20)

    class Meta:
        verbose_name_plural = "Staff"

    def __str__(self):
        return f"{self.name} ({self.get_role_display()})"