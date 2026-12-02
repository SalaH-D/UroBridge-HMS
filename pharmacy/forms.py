from django import forms

from .models import Medicine


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ["name", "form", "manufacturer", "unit_price", "stock_quantity", "reorder_level", "expiry_date"]
        widgets = {
            "expiry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }
        labels = {
            "unit_price": "Unit price (Tk)",
            "stock_quantity": "Stock quantity",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"
            else:
                field.widget.attrs["class"] = "form-control"
        self.fields["name"].widget.attrs["placeholder"] = "e.g. Tamsulosin 0.4 mg"