from django.conf import settings
from django.db import models


class CKDAssessment(models.Model):
    patient = models.ForeignKey("patients.Patient", on_delete=models.SET_NULL, null=True, blank=True, related_name="ckd_assessments")
    inputs = models.JSONField()
    probability = models.FloatField(help_text="Predicted CKD risk in percent")
    risk_level = models.CharField(max_length=10)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        who = self.patient.name if self.patient else "Walk-in"
        return f"{who} - {self.risk_level} ({self.probability}%)"