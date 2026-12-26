# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Supplier pages (US-05).

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .models import Supplier
from .supplier_forms import SupplierForm


@login_required
def supplier_list(request):
    suppliers = Supplier.objects.prefetch_related("products").all()

    return render(
        request,
        "inventory/supplier_list.html",
        {"suppliers": suppliers},
    )


@login_required
def supplier_create(request):
    form = SupplierForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("supplier-list")

    return render(
        request,
        "inventory/supplier_form.html",
        {"form": form, "page_title": "Create Supplier"},
    )


@login_required
def supplier_update(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)

    form = SupplierForm(
        request.POST if request.method == "POST" else None,
        instance=supplier,
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("supplier-list")

    return render(
        request,
        "inventory/supplier_form.html",
        {"form": form, "page_title": "Update Supplier"},
    )