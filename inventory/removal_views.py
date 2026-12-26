# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Stock removal page (US-12).

import uuid
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .models import StockBalance, StockRemoval
from .removal_services import record_removal


class StockChoice(forms.ModelChoiceField):
    def label_from_instance(self, stock):
        status = "expired" if stock.batch.is_expired else "not expired"
        return (f"{stock.batch.product.name} · {stock.batch} (#{stock.batch_id}) · "
                f"{stock.location.code} · {stock.on_hand_quantity} on hand, "
                f"{stock.damaged_quantity} damaged · {status}")


class RemovalForm(forms.Form):
    number = forms.UUIDField(widget=forms.HiddenInput, initial=uuid.uuid4)
    stock = StockChoice(
        queryset=StockBalance.objects.filter(on_hand_quantity__gt=0).select_related(
            "batch__product", "location"),
        label="Product · batch · location", empty_label="Choose stock")
    reason = forms.ChoiceField(choices=StockRemoval.Reason.choices)
    quantity = forms.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0.001"),
                                  label="Removed quantity")
    damaged_portion = forms.DecimalField(
        max_digits=12, decimal_places=3, min_value=0, required=False,
        help_text="Expiration only: how many of the removed units were already marked as damaged. "
                  "Enter 0 if none.")


@login_required
@require_http_methods(["GET", "POST"])
def removals(request):
    form = RemovalForm(request.POST if request.method == "POST" else None)
    # A repeated confirmation must be reported even if the stock is now empty.
    if request.method == "POST":
        form.fields["stock"].queryset = StockBalance.objects.select_related(
            "batch__product", "location")
    if form.is_valid():
        data = form.cleaned_data
        try:
            record = record_removal(request.user, data["number"], data["stock"].pk,
                                    data["quantity"], data["reason"], data["damaged_portion"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, f"Removal {record.number} recorded. Stock updated.")
            return redirect("removals")
    records = StockRemoval.objects.select_related("employee", "batch__product", "location")
    return render(request, "inventory/removals.html",
                  {"form": form, "records": records.order_by("-completed_at", "-pk")[:20]})
