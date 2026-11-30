from decimal import Decimal

from django import forms

from .models import BillItem, Payment


class BillItemForm(forms.ModelForm):
    class Meta:
        model = BillItem
        fields = ["description", "amount"]
        widgets = {
            "description": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. USG of KUB region"}),
            "amount": forms.NumberInput(attrs={"class": "form-control", "placeholder": "Amount", "step": "0.01"}),
        }

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Amount must be greater than zero.")
        return amount


class DiscountForm(forms.Form):
    discount = forms.DecimalField(
        min_value=Decimal("0"), max_digits=10, decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm", "step": "0.01"}),
    )

    def __init__(self, *args, bill=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.bill = bill

    def clean_discount(self):
        discount = self.cleaned_data["discount"]
        if self.bill and discount > self.bill.subtotal:
            raise forms.ValidationError("Discount cannot be more than the subtotal.")
        return discount


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["amount", "method"]
        widgets = {
            "amount": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "method": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, bill=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.bill = bill

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Amount must be greater than zero.")
        if self.bill and amount > self.bill.due:
            raise forms.ValidationError(f"Amount cannot be more than the due (Tk {self.bill.due}).")
        return amount