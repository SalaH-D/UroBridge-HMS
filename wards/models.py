import math

from django.conf import settings
from django.db import models
from django.utils import timezone


class Ward(models.Model):
    class WardType(models.TextChoices):
        GENERAL = "GENERAL", "General ward"
        CABIN = "CABIN", "Cabin"
        POST_OP = "POST_OP", "Post-operative"
        ICU = "ICU", "ICU"
        ISOLATION = "ISOLATION", "Transplant isolation"

    name = models.CharField(max_length=100, unique=True)
    ward_type = models.CharField(max_length=10, choices=WardType.choices)
    floor = models.CharField(max_length=30, blank=True)
    daily_charge = models.DecimalField("Daily bed charge (Tk)", max_digits=8, decimal_places=2)

    class Meta:
        ordering = ["name"]

    @property
    def occupied_count(self):
        return self.beds.filter(status=Bed.Status.OCCUPIED).count()

    def __str__(self):
        return self.name


class Bed(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        OCCUPIED = "OCCUPIED", "Occupied"
        MAINTENANCE = "MAINTENANCE", "Under maintenance"

    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="beds")
    bed_number = models.CharField(max_length=10)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.AVAILABLE)

    class Meta:
        ordering = ["ward__name", "bed_number"]
        constraints = [models.UniqueConstraint(fields=["ward", "bed_number"], name="unique_bed_per_ward")]

    @property
    def current_admission(self):
        return self.admissions.filter(status=Admission.Status.ADMITTED).select_related("patient").first()

    def __str__(self):
        return f"{self.ward.name} - Bed {self.bed_number}"


class Admission(models.Model):
    class Status(models.TextChoices):
        ADMITTED = "ADMITTED", "Admitted"
        DISCHARGED = "DISCHARGED", "Discharged"

    admission_no = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="admissions")
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="admissions")
    doctor = models.ForeignKey(
        "doctors.Doctor", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="admissions", verbose_name="Attending doctor",
    )
    reason = models.CharField("Reason for admission", max_length=255)
    admitted_at = models.DateTimeField(default=timezone.now)
    discharged_at = models.DateTimeField(null=True, blank=True)
    discharge_summary = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ADMITTED)
    bill = models.ForeignKey("billing.Bill", on_delete=models.SET_NULL, null=True, blank=True, related_name="admissions")
    admitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    discharged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-admitted_at"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.admission_no:
            self.admission_no = f"ADM-{self.pk:05d}"
            super().save(update_fields=["admission_no"])

    @property
    def days(self):
        """Days in hospital, counting any part of a day as a full day (minimum 1)."""
        end = self.discharged_at or timezone.now()
        return max(1, math.ceil((end - self.admitted_at).total_seconds() / 86400))

    @property
    def bed_charge(self):
        return self.bed.ward.daily_charge * self.days

    def __str__(self):
        return f"{self.admission_no} - {self.patient.name}"