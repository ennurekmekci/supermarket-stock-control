# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Stock and batch expiration pages (US-03, US-04).

from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.shortcuts import render

from .models import Product, ProductBatch, StockBalance


@login_required
def stock_overview(request):
    products = Product.objects.all()

    balances = list(
        StockBalance.objects.select_related(
            "batch__product",
            "location",
        ).all()
    )

    totals = {}

    for product in products:
        totals[product.pk] = {
            "product": product,
            "on_hand": Decimal("0"),
            "damaged": Decimal("0"),
            "saleable": Decimal("0"),
        }

    for balance in balances:
        total = totals[balance.batch.product_id]
        total["on_hand"] += balance.on_hand_quantity
        total["damaged"] += balance.damaged_quantity
        total["saleable"] += balance.saleable_quantity

    return render(
        request,
        "inventory/stock_overview.html",
        {
            "balances": balances,
            "product_totals": list(totals.values()),
        },
    )


@login_required
def batch_expiration_list(request):
    batches = ProductBatch.objects.select_related("product").order_by(
        F("expiration_date").asc(nulls_last=True),
        "product__name",
        "batch_code",
        "pk",
    )

    return render(
        request,
        "inventory/batch_expiration_list.html",
        {"batches": batches},
    )