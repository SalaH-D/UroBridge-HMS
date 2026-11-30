from django.db import models
from django.db.models import Max

from doctors.models import Doctor
from patients.models import Patient


class Appointment(models.Model):
    class Status(models.TextChoices):
        BOOKED = "BOOKED", "Booked"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    TIME_SLOTS = [
        ("09:00", "09:00 AM"), ("09:30", "09:30 AM"), ("10:00", "10:00 AM"), ("10:30", "10:30 AM"),
        ("11:00", "11:00 AM"), ("11:30", "11:30 AM"), ("12:00", "12:00 PM"), ("12:30", "12:30 PM"),
        ("16:00", "04:00 PM"), ("16:30", "04:30 PM"), ("17:00", "05:00 PM"), ("17:30", "05:30 PM"),
        ("18:00", "06:00 PM"), ("18:30", "06:30 PM"), ("19:00", "07:00 PM"), ("19:30", "07:30 PM"),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="appointments")
    doctor = models.ForeignKey(Doctor, on_delete=models.PROTECT, related_name="appointments")
    appointment_date = models.DateField()
    time_slot = models.CharField(max_length=5, choices=TIME_SLOTS)
    token_no = models.PositiveIntegerField(default=0, editable=False)
    reason = models.CharField("Problem / Symptoms", max_length=255, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.BOOKED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["appointment_date", "time_slot"]

    def save(self, *args, **kwargs):
        if not self.token_no:
            last = Appointment.objects.filter(
                doctor=self.doctor, appointment_date=self.appointment_date
            ).aggregate(m=Max("token_no"))["m"] or 0
            self.token_no = last + 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Token #{self.token_no} - {self.patient.name} with {self.doctor.name} ({self.appointment_date})"


class Prescription(models.Model):
    appointment = models.OneToOneField(Appointment, on_delete=models.CASCADE, related_name="prescription")
    diagnosis = models.TextField()
    advice = models.TextField(blank=True)
    follow_up_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Prescription - {self.appointment.patient.name} ({self.created_at:%d %b %Y})"


class PrescriptionItem(models.Model):
    class Instruction(models.TextChoices):
        AFTER = "AFTER", "After meal"
        BEFORE = "BEFORE", "Before meal"
        WITH = "WITH", "With meal"
        BEDTIME = "BEDTIME", "At bedtime"
        AS_NEEDED = "AS_NEEDED", "When needed"

    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name="items")
    medicine_name = models.CharField(max_length=150)
    dosage = models.CharField(max_length=50)
    duration = models.CharField(max_length=50)
    instruction = models.CharField(max_length=10, choices=Instruction.choices, default=Instruction.AFTER)

    def __str__(self):
        return f"{self.medicine_name} ({self.dosage})"