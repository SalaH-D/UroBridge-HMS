from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone

from .models import Appointment, Prescription, PrescriptionItem


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["patient", "doctor", "appointment_date", "time_slot", "reason"]
        widgets = {
            "appointment_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            else:
                field.widget.attrs["class"] = "form-control"

    def clean_appointment_date(self):
        date = self.cleaned_data["appointment_date"]
        if date < timezone.localdate():
            raise forms.ValidationError("Appointment date cannot be in the past.")
        return date

    def clean(self):
        cleaned = super().clean()
        doctor = cleaned.get("doctor")
        date = cleaned.get("appointment_date")
        slot = cleaned.get("time_slot")
        if doctor and date and slot:
            taken = Appointment.objects.filter(
                doctor=doctor, appointment_date=date, time_slot=slot
            ).exclude(status=Appointment.Status.CANCELLED)
            if self.instance.pk:
                taken = taken.exclude(pk=self.instance.pk)
            if taken.exists():
                self.add_error("time_slot", "This time slot is already booked for this doctor. Please choose another.")
        return cleaned


class PrescriptionForm(forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ["diagnosis", "advice", "follow_up_date"]
        widgets = {
            "diagnosis": forms.Textarea(attrs={"rows": 3, "class": "form-control",
                                               "placeholder": "e.g. Right ureteric stone (8 mm) with mild hydronephrosis"}),
            "advice": forms.Textarea(attrs={"rows": 3, "class": "form-control",
                                            "placeholder": "e.g. Drink 3 litres of water daily. Avoid red meat."}),
            "follow_up_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"),
        }


PrescriptionItemFormSet = inlineformset_factory(
    Prescription,
    PrescriptionItem,
    fields=["medicine_name", "dosage", "duration", "instruction"],
    extra=4,
    min_num=1,
    validate_min=True,
    can_delete=False,
    widgets={
        "medicine_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Cap. Tamsulosin 0.4 mg"}),
        "dosage": forms.TextInput(attrs={"class": "form-control", "placeholder": "0+0+1"}),
        "duration": forms.TextInput(attrs={"class": "form-control", "placeholder": "30 days"}),
        "instruction": forms.Select(attrs={"class": "form-select"}),
    },
)