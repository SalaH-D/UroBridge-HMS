from django import forms

from doctors.models import Doctor
from patients.models import Patient

from .models import LabReport, LabTest


class TestChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.name} - Tk {obj.price:.0f}"


class LabOrderForm(forms.Form):
    patient = forms.ModelChoiceField(
        queryset=Patient.objects.order_by("name"),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    doctor = forms.ModelChoiceField(
        queryset=Doctor.objects.order_by("name"), required=False, label="Referred by",
        empty_label="- Self / walk-in -", widget=forms.Select(attrs={"class": "form-select"}),
    )
    tests = TestChoiceField(
        queryset=LabTest.objects.filter(is_active=True),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Select at least one test."},
    )


class LabResultForm(forms.ModelForm):
    class Meta:
        model = LabReport
        fields = ["result", "result_file", "remarks"]
        labels = {
            "result": "Result / findings",
            "result_file": "Attach report file (PDF, JPG or PNG, max 5 MB)",
            "remarks": "Remarks (optional)",
        }
        widgets = {
            "result": forms.Textarea(attrs={"rows": 5, "class": "form-control",
                                            "placeholder": "e.g. Serum Creatinine: 1.4 mg/dL"}),
            "result_file": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "remarks": forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
        }

    def clean_result_file(self):
        f = self.cleaned_data.get("result_file")
        if f and hasattr(f, "size") and f.size > 5 * 1024 * 1024:
            raise forms.ValidationError("File is too large. Maximum size is 5 MB.")
        return f

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("result") and not cleaned.get("result_file"):
            raise forms.ValidationError("Enter the result or attach a report file.")
        return cleaned