from django import forms

from .models import Admission, Bed


class BedChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.ward.name} - Bed {obj.bed_number}  (Tk {obj.ward.daily_charge:.0f}/day)"


class AdmissionForm(forms.ModelForm):
    bed = BedChoiceField(queryset=Bed.objects.none())

    class Meta:
        model = Admission
        fields = ["patient", "bed", "doctor", "reason"]
        widgets = {
            "reason": forms.TextInput(attrs={"placeholder": "e.g. Right PCNL for renal stone"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["bed"].queryset = Bed.objects.filter(status=Bed.Status.AVAILABLE).select_related("ward")
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            else:
                field.widget.attrs["class"] = "form-control"

    def clean_patient(self):
        patient = self.cleaned_data["patient"]
        current = Admission.objects.filter(patient=patient, status=Admission.Status.ADMITTED).select_related("bed__ward").first()
        if current:
            raise forms.ValidationError(f"{patient.name} is already admitted in {current.bed}.")
        return patient


class DischargeForm(forms.ModelForm):
    class Meta:
        model = Admission
        fields = ["discharge_summary"]
        widgets = {
            "discharge_summary": forms.Textarea(attrs={
                "rows": 6, "class": "form-control",
                "placeholder": "Procedure done, condition at discharge, medicines and advice, follow-up date...",
            }),
        }

    def clean_discharge_summary(self):
        text = self.cleaned_data["discharge_summary"].strip()
        if len(text) < 10:
            raise forms.ValidationError("Please write a proper discharge summary.")
        return text
    