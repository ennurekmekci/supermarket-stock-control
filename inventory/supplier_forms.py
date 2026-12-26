# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Supplier form (US-05).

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