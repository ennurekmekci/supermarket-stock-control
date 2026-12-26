# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Goods receiving pages (US-08).

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import GoodsReceipt, PurchaseOrder
from .receiving_forms import ReceiptLineFormSet, StockLocationForm
from .receiving_services import (
    RECEIVABLE_STATUSES,
    confirm_receipt,
    create_receipt,
    outstanding_quantity,
    received_quantity,
)


@login_required
def receipt_create(request, order_id):
    order = get_object_or_404(
        PurchaseOrder.objects.select_related("supplier"),
        pk=order_id,
    )

    if order.status not in RECEIVABLE_STATUSES:
        messages.error(
            request,
            "Deliveries require a Sent or Partially Received order.",
        )
        return redirect("order-detail", pk=order.pk)

    formset = ReceiptLineFormSet(
        request.POST if request.method == "POST" else None,
        prefix="lines",
        form_kwargs={"order": order},
    )
    errors = []

    if request.method == "POST" and formset.is_valid():
        lines = [
            form.cleaned_data
            for form in formset
            if form.cleaned_data
            and not form.cleaned_data.get("DELETE", False)
        ]

        try:
            receipt = create_receipt(
                actor=request.user,
                order_id=order.pk,
                lines=lines,
            )
        except ValidationError as error:
            errors = error.messages
        else:
            messages.success(
                request,
                "Receipt saved. Review and confirm it to update stock.",
            )
            return redirect("receipt-detail", pk=receipt.pk)

    order_quantities = [
        {
            "line": line,
            "received": received_quantity(line),
            "outstanding": outstanding_quantity(line),
        }
        for line in order.lines.select_related("product")
    ]

    return render(
        request,
        "inventory/receipt_form.html",
        {
            "order": order,
            "formset": formset,
            "errors": errors,
            "order_quantities": order_quantities,
        },
    )


@login_required
def receipt_detail(request, pk):
    receipt = get_object_or_404(
        GoodsReceipt.objects.select_related(
            "order__supplier",
            "received_by",
        ),
        pk=pk,
    )
    lines = receipt.lines.select_related(
        "order_line__product",
        "batch",
        "location",
    )

    return render(
        request,
        "inventory/receipt_detail.html",
        {"receipt": receipt, "lines": lines},
    )


@login_required
@require_POST
def receipt_confirm(request, pk):
    get_object_or_404(GoodsReceipt, pk=pk)

    try:
        confirm_receipt(actor=request.user, receipt_id=pk)
    except ValidationError as error:
        for message in error.messages:
            messages.error(request, message)
    else:
        messages.success(
            request,
            "Receipt confirmed. Stock and order status updated.",
        )

    return redirect("receipt-detail", pk=pk)


@login_required
def stock_location_create(request):
    form = StockLocationForm(
        request.POST if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Stock location created.")
        return redirect("stock-location-create")

    return render(
        request,
        "inventory/stock_location_form.html",
        {"form": form},
    )