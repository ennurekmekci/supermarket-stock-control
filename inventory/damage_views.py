# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Damage recording page (US-11).

import uuid
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .damage_services import record_damage
from .models import DamageRecord, StockBalance


class StockChoice(forms.ModelChoiceField):
    def label_from_instance(self, stock):
        available = stock.on_hand_quantity - stock.damaged_quantity
        return (f"{stock.batch.product.name} · {stock.batch} (#{stock.batch_id}) · "
                f"{stock.location.code} · {available} undamaged {stock.batch.product.unit_of_measure}")


class DamageForm(forms.Form):
    number = forms.UUIDField(widget=forms.HiddenInput, initial=uuid.uuid4)
    stock = StockChoice(queryset=StockBalance.objects.select_related("batch__product", "location"),
                        label="Product · batch · location", empty_label="Choose stock")
    quantity = forms.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"))
    reason = forms.CharField(max_length=250)


@login_required
@require_http_methods(["GET", "POST"])
def damage(request):
    form = DamageForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        data = form.cleaned_data
        try:
            record = record_damage(request.user, data["number"], data["stock"].pk,
                                   data["quantity"], data["reason"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, f"Damage {record.number} recorded. Physical stock is unchanged.")
            return redirect("damage")
    records = DamageRecord.objects.select_related("employee", "batch__product", "location")
    return render(request, "inventory/damage.html",
                  {"form": form, "records": records.order_by("-recorded_at", "-pk")[:20]})
