from django.contrib.auth.models import AbstractUser
from django.db import models

from .permissions import PERMISSIONS


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        DOCTOR = "DOCTOR", "Doctor"
        NURSE = "NURSE", "Nurse"
        RECEPTIONIST = "RECEPTIONIST", "Receptionist"
        PHARMACIST = "PHARMACIST", "Pharmacist"
        LAB_TECH = "LAB_TECH", "Lab Technician"
        ACCOUNTANT = "ACCOUNTANT", "Accountant"
        PATIENT = "PATIENT", "Patient"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PATIENT)
    phone = models.CharField(max_length=20, blank=True)

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def can(self, permission):
        if self.is_superuser:
            return True
        return self.role in PERMISSIONS.get(permission, set())

    @property
    def is_doctor(self):
        return self.role == self.Role.DOCTOR and hasattr(self, "doctor_profile")

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"