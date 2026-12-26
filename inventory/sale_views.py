# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Sales page (US-10).

import uuid

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .models import Sale, StockBalance
from .sale_services import record_sale


class SaleForm(forms.Form):
    number = forms.UUIDField(widget=forms.HiddenInput)


class LineForm(forms.Form):
    source = forms.IntegerField(min_value=1, max_value=2**63 - 1)
    quantity = forms.DecimalField(max_digits=12, decimal_places=3)


@login_required
@require_http_methods(["GET", "POST"])
def sales(request):
    form = SaleForm(request.POST if request.method == "POST" else None,
                    initial={"number": uuid.uuid4()})
    rows = [("", "")]
    if request.method == "POST" and form.is_valid():
        sources = request.POST.getlist("source")
        amounts = request.POST.getlist("quantity")
        if len(sources) != len(amounts):
            form.add_error(None, "Each line needs a shelf batch and quantity.")
        else:
            rows = list(zip(sources, amounts)) or rows
            lines = []
            for index, (source, amount) in enumerate(rows, 1):
                entry = LineForm({"source": source, "quantity": amount})
                if not entry.is_valid():
                    form.add_error(None, f"Line {index} needs a shelf batch and valid quantity.")
                else:
                    lines.append((entry.cleaned_data["source"], entry.cleaned_data["quantity"]))
            if not form.errors:
                try:
                    sale = record_sale(request.user, form.cleaned_data["number"], lines)
                except ValidationError as error:
                    form.add_error(None, error)
                else:
                    messages.success(request, f"Sale {sale.number} recorded. Stock updated.")
                    return redirect("sales")

    sources = StockBalance.objects.filter(location__location_type="Shelf").select_related(
        "batch__product", "location").order_by("batch__product__name", "pk")
    history = Sale.objects.select_related("employee").prefetch_related(
        "lines__batch__product", "lines__shelf").order_by("-completed_at")[:20]
    return render(request, "inventory/sales.html", {
        "form": form, "rows": rows, "sources": sources, "history": history,
    })
