from decimal import Decimal
from django import forms
from django.forms import formset_factory

from .models import Product, Supplier


class PurchaseOrderForm(forms.Form):
    supplier = forms.ModelChoiceField(
        queryset=Supplier.objects.all(),
    )


class PurchaseOrderLineForm(forms.Form):
    product = forms.ModelChoiceField(
        queryset=Product.objects.all(),
    )
    ordered_quantity = forms.DecimalField(
        max_digits=12,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    agreed_unit_price = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0"),
    )


PurchaseOrderLineFormSet = formset_factory(
    PurchaseOrderLineForm,
    extra=3,
    can_delete=True,
    min_num=1,
    validate_min=True,
    max_num=100,
    validate_max=True,
)