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


class MedicineChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.name}  |  stock {obj.stock_quantity}  |  Tk {obj.unit_price}"


class DispenseLineForm(forms.Form):
    medicine = MedicineChoiceField(
        queryset=Medicine.objects.none(), required=False, empty_label="- Not dispensed -",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    quantity = forms.IntegerField(
        min_value=1, required=False,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Qty"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only medicines that are in stock and not expired can be dispensed.
        self.fields["medicine"].queryset = Medicine.objects.filter(
            stock_quantity__gt=0, expiry_date__gte=timezone.localdate()
        )

    def clean(self):
        cleaned = super().clean()
        med = cleaned.get("medicine")
        qty = cleaned.get("quantity")
        if med:
            if not qty:
                self.add_error("quantity", "Enter the quantity.")
            elif qty > med.stock_quantity:
                self.add_error("quantity", f"Only {med.stock_quantity} in stock.")
        return cleaned