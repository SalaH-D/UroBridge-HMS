from django import forms

from .models import Department, Doctor, Staff


class StyledModelForm(forms.ModelForm):
    """Adds Bootstrap classes to every field."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "form-check-input"
            elif isinstance(widget, forms.Select):
                widget.attrs["class"] = "form-select"
            elif isinstance(widget, forms.Textarea):
                widget.attrs.update({"class": "form-control", "rows": 3})
            else:
                widget.attrs["class"] = "form-control"


class DepartmentForm(StyledModelForm):
    class Meta:
        model = Department
        fields = "__all__"


class DoctorForm(StyledModelForm):
    class Meta:
        model = Doctor
        fields = "__all__"


class StaffForm(StyledModelForm):
    class Meta:
        model = Staff
        fields = "__all__"
        