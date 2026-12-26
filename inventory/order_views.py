# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Purchase order pages (US-06, US-07).

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import PurchaseOrder
from .order_forms import PurchaseOrderForm, PurchaseOrderLineFormSet
from .order_services import (
    approve_order,
    cancel_order,
    create_order,
    send_order,
    update_order,
)


@login_required
def order_list(request):
    orders = PurchaseOrder.objects.select_related(
        "supplier",
        "created_by",
        "approved_by",
    )

    return render(
        request,
        "inventory/order_list.html",
        {"orders": orders},
    )


@login_required
def order_detail(request, pk):
    order = get_object_or_404(
        PurchaseOrder.objects.select_related(
            "supplier",
            "created_by",
            "approved_by",
        ),
        pk=pk,
    )

    return render(
        request,
        "inventory/order_detail.html",
        {
            "order": order,
            "lines": order.lines.select_related("product"),
        },
    )


@login_required
def order_edit(request, pk=None):
    order = None

    if pk is not None:
        order = get_object_or_404(PurchaseOrder, pk=pk)

        if order.status not in (
            PurchaseOrder.Status.DRAFT,
            PurchaseOrder.Status.APPROVED,
        ):
            messages.error(
                request,
                "Only Draft or Approved orders can be edited.",
            )
            return redirect("order-detail", pk=order.pk)

    initial_lines = []

    if order is not None:
        initial_lines = [
            {
                "product": line.product_id,
                "ordered_quantity": line.ordered_quantity,
                "agreed_unit_price": line.agreed_unit_price,
            }
            for line in order.lines.all()
        ]

    post_data = request.POST if request.method == "POST" else None

    form = PurchaseOrderForm(
        post_data,
        initial={"supplier": order.supplier_id} if order else None,
    )
    formset = PurchaseOrderLineFormSet(
        post_data,
        initial=initial_lines,
        prefix="lines",
    )

    if request.method == "POST":
        form_valid = form.is_valid()
        lines_valid = formset.is_valid()

        if form_valid and lines_valid:
            lines = [
                line_form.cleaned_data
                for line_form in formset.forms
                if line_form.cleaned_data
                and not line_form.cleaned_data.get("DELETE", False)
            ]

            try:
                if order is None:
                    saved_order = create_order(
                        actor=request.user,
                        supplier=form.cleaned_data["supplier"],
                        lines=lines,
                    )
                else:
                    saved_order = update_order(
                        actor=request.user,
                        order_id=order.pk,
                        supplier=form.cleaned_data["supplier"],
                        lines=lines,
                    )
            except ValidationError as error:
                form.add_error(
                    None,
                    ValidationError(error.messages),
                )
            else:
                messages.success(request, "Draft order saved.")
                return redirect("order-detail", pk=saved_order.pk)

    return render(
        request,
        "inventory/order_form.html",
        {
            "form": form,
            "formset": formset,
            "order": order,
        },
    )


@login_required
@require_POST
def order_action(request, pk, action):
    get_object_or_404(PurchaseOrder, pk=pk)

    actions = {
        "approve": approve_order,
        "send": send_order,
        "cancel": cancel_order,
    }
    operation = actions.get(action)

    if operation is None:
        return redirect("order-detail", pk=pk)

    try:
        operation(actor=request.user, order_id=pk)
    except ValidationError as error:
        for message in error.messages:
            messages.error(request, message)
    else:
        messages.success(request, "Order status updated.")

    return redirect("order-detail", pk=pk)