# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Shelf transfer page (US-09).

import uuid
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .models import ReplenishmentTask, StockBalance, StockLocation, StockTransfer
from .transfer_services import confirm, plan


def quantity(**kwargs):
    return forms.DecimalField(max_digits=12, decimal_places=3, **kwargs)


class PlanForm(forms.Form):
    source = forms.ModelChoiceField(StockBalance.objects.filter(
        location__location_type="Storage").select_related("batch__product", "location"))
    shelf = forms.ModelChoiceField(StockLocation.objects.filter(location_type="Shelf"))
    planned = quantity(min_value=Decimal("0.001"))
    reason = forms.CharField(max_length=200)
    minimum = quantity(required=False, min_value=0)
    target = quantity(required=False, min_value=Decimal("0.001"))


class TransferForm(forms.Form):
    task_id = forms.IntegerField(widget=forms.HiddenInput)
    number = forms.UUIDField(widget=forms.HiddenInput)
    amount = quantity(min_value=Decimal("0.001"))


@login_required
@require_http_methods(["GET", "POST"])
def transfers(request):
    planning = request.POST.get("action") == "plan"
    form = PlanForm(request.POST if planning else None)
    error = None
    if request.method == "POST":
        entry = form if planning else TransferForm(request.POST)
        if entry.is_valid():
            try:
                if planning:
                    plan(request.user, **entry.cleaned_data)
                    messages.success(request, "Task created. Stock is unchanged.")
                else:
                    confirm(request.user, **entry.cleaned_data)
                    messages.success(request, "Transfer confirmed.")
                return redirect("transfers")
            except ValidationError as exc:
                error = " ".join(exc.messages)
            except ReplenishmentTask.DoesNotExist:
                error = "Task not found."
        elif not planning:
            error = "Invalid transfer. Check the quantity and try again."
    tasks = ReplenishmentTask.objects.filter(assigned_to=request.user).select_related(
        "source__batch__product", "source__location", "rule__shelf").prefetch_related(
        "transfers").order_by("-pk")
    for task in tasks:
        if task.status in ("Pending", "In Progress"):
            task.entry = TransferForm(initial={"task_id": task.pk, "number": uuid.uuid4()},
                                      auto_id=f"task_{task.pk}_%s")
    history = StockTransfer.objects.select_related("employee", "task__source__batch__product",
        "task__source__location", "task__rule__shelf").order_by("-pk")
    return render(request, "inventory/transfers.html", {
        "form": form, "tasks": tasks, "history": history, "error": error})
