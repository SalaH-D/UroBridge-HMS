from django import forms

from patients.models import Patient


class CKDForm(forms.Form):
    patient = forms.ModelChoiceField(queryset=Patient.objects.order_by("name"), required=False,
                                     empty_label="- Not registered / walk-in -")
    age = forms.IntegerField(min_value=1, max_value=120, required=False, help_text="Filled from the patient record if left blank.")
    bp = forms.IntegerField(label="Blood pressure - diastolic (mm Hg)", min_value=30, max_value=200)
    bgr = forms.FloatField(label="Random blood glucose (mg/dL)", required=False, min_value=0,
                           help_text="mmol/L x 18 = mg/dL")
    bu = forms.FloatField(label="Blood urea (mg/dL)", min_value=0)
    sc = forms.FloatField(label="Serum creatinine (mg/dL)", min_value=0)
    sod = forms.FloatField(label="Sodium (mEq/L)", required=False, min_value=0)
    pot = forms.FloatField(label="Potassium (mEq/L)", required=False, min_value=0)
    hemo = forms.FloatField(label="Haemoglobin (g/dL)", min_value=0)
    htn = forms.BooleanField(label="Has high blood pressure", required=False)
    dm = forms.BooleanField(label="Has diabetes", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            else:
                field.widget.attrs["class"] = "form-control"

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("age") and cleaned.get("patient"):
            cleaned["age"] = cleaned["patient"].age
        if not cleaned.get("age"):
            self.add_error("age", "Enter the age or choose a registered patient.")
        return cleaned