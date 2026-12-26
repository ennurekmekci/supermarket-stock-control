# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Goods receipt forms (US-08).

from decimal import Decimal

from django import forms
from django.forms import formset_factory

from .models import PurchaseOrderLine, StockLocation


class StockLocationForm(forms.ModelForm):
    class Meta:
        model = StockLocation
        fields = ["code", "name", "location_type"]


class ReceiptLineForm(forms.Form):
    order_line = forms.ModelChoiceField(
        queryset=PurchaseOrderLine.objects.none(),
        label="Order line",
    )
    batch_code = forms.CharField(max_length=50)
    expiration_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Required for products with expiration tracking.",
    )
    location = forms.ModelChoiceField(
        queryset=StockLocation.objects.filter(
            location_type=StockLocation.LocationType.STORAGE,
        ),
        label="Receiving location",
    )
    accepted_quantity = forms.DecimalField(
        max_digits=12,
        decimal_places=3,
        min_value=Decimal("0.001"),
        help_text="Enter only undamaged, unexpired units.",
    )
    actual_unit_price = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0"),
    )
    is_damaged = forms.BooleanField(
        required=False,
        label="These units are damaged",
        help_text="Damaged units cannot be accepted into stock.",
    )

    def __init__(self, *args, order, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["order_line"].queryset = (
            order.lines.select_related("product").order_by("line_number")
        )

    def clean(self):
        cleaned = super().clean()

        if cleaned.get("is_damaged"):
            self.add_error(
                "is_damaged",
                "Damaged units cannot be accepted. "
                "Exclude them from the accepted quantity.",
            )

        order_line = cleaned.get("order_line")
        expiration_date = cleaned.get("expiration_date")

        if order_line is not None:
            if (
                order_line.product.requires_expiration_tracking
                and expiration_date is None
            ):
                self.add_error(
                    "expiration_date",
                    "This product requires an expiration date.",
                )

        return cleaned


ReceiptLineFormSet = formset_factory(
    ReceiptLineForm,
    extra=2,
    can_delete=True,
    min_num=1,
    validate_min=True,
    max_num=100,
    validate_max=True,
)