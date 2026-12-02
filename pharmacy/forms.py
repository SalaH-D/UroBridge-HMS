from django import forms
from django.utils import timezone

from .models import Medicine, StockIn


def _style(form):
    for field in form.fields.values():
        if isinstance(field.widget, forms.Select):
            field.widget.attrs["class"] = "form-select"
        else:
            field.widget.attrs["class"] = "form-control"


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ["name", "form", "manufacturer", "unit_price", "stock_quantity", "reorder_level", "expiry_date"]
        widgets = {"expiry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        labels = {"unit_price": "Unit price (Tk)", "stock_quantity": "Stock quantity"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)
        self.fields["name"].widget.attrs["placeholder"] = "e.g. Tamsulosin 0.4 mg"


class StockInForm(forms.ModelForm):
    class Meta:
        model = StockIn
        fields = ["medicine", "quantity", "batch_no", "supplier", "unit_cost", "expiry_date"]
        widgets = {"expiry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)
        self.fields["batch_no"].widget.attrs["placeholder"] = "e.g. TMS-2611"
        self.fields["supplier"].widget.attrs["placeholder"] = "e.g. Company depot / distributor name"

    def clean_quantity(self):
        qty = self.cleaned_data["quantity"]
        if qty <= 0:
            raise forms.ValidationError("Quantity must be at least 1.")
        return qty

    def clean_expiry_date(self):
        date = self.cleaned_data["expiry_date"]
        if date <= timezone.localdate():
            raise forms.ValidationError("You cannot receive a batch that is already expired.")
        return date