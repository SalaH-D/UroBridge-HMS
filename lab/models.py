from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models


class LabTest(models.Model):
    class Category(models.TextChoices):
        PATHOLOGY = "PATHOLOGY", "Pathology"
        BIOCHEMISTRY = "BIOCHEMISTRY", "Biochemistry"
        MICROBIOLOGY = "MICROBIOLOGY", "Microbiology"
        IMAGING = "IMAGING", "Imaging"
        SPECIAL = "SPECIAL", "Special test"

    name = models.CharField(max_length=150, unique=True)
    category = models.CharField(max_length=15, choices=Category.choices)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    normal_range = models.CharField(max_length=150, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class LabReport(models.Model):
    class Status(models.TextChoices):
        ORDERED = "ORDERED", "Ordered"
        COLLECTED = "COLLECTED", "Sample collected"
        COMPLETED = "COMPLETED", "Completed"

    report_no = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="lab_reports")
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name="reports")
    appointment = models.ForeignKey(
        "appointments.Appointment", on_delete=models.SET_NULL, null=True, blank=True, related_name="lab_reports"
    )
    doctor = models.ForeignKey(
        "doctors.Doctor", on_delete=models.SET_NULL, null=True, blank=True, related_name="lab_reports"
    )
    bill = models.ForeignKey("billing.Bill", on_delete=models.SET_NULL, null=True, blank=True, related_name="lab_reports")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ORDERED)
    result = models.TextField(blank=True)
    result_file = models.FileField(
        upload_to="lab_reports/%Y/%m/", blank=True,
        validators=[FileExtensionValidator(["pdf", "jpg", "jpeg", "png"])],
    )
    remarks = models.TextField(blank=True)
    ordered_at = models.DateTimeField(auto_now_add=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    ordered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        ordering = ["-ordered_at"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.report_no:
            self.report_no = f"LAB-{self.pk:05d}"
            super().save(update_fields=["report_no"])

    @property
    def file_is_image(self):
        return bool(self.result_file) and self.result_file.name.lower().endswith((".jpg", ".jpeg", ".png"))

    def __str__(self):
        return f"{self.report_no} - {self.test.name} ({self.patient.name})"