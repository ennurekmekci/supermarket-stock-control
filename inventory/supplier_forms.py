from django import forms

from .models import Supplier


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = [
            "code",
            "business_name",
            "contact_phone",
            "email",
            "products",
        ]
        widgets = {
            "products": forms.CheckboxSelectMultiple(),
        }