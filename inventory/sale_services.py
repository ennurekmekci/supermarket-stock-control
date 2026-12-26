# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Sale rules (US-10).

from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import Employee, Sale, SaleLine, StockBalance


@transaction.atomic
def record_sale(employee, number, lines):
    if not Employee.objects.filter(pk=employee.pk, is_active=True).exists():
        raise PermissionDenied
    if not lines:
        raise ValidationError("Enter at least one sale line.")
    sale, created = Sale.objects.get_or_create(number=number, defaults={"employee": employee})
    if not created:
        raise ValidationError("This sale has already been recorded. Stock is unchanged.")

    # Validate each line before combining quantities from the same shelf and batch.
    quantities = defaultdict(Decimal)
    entries = []
    field = SaleLine._meta.get_field("sold_quantity")
    for balance_id, amount in lines:
        quantity = field.clean(amount, None)
        if quantity <= 0:
            raise ValidationError("Sold quantity must be positive.")
        quantities[balance_id] += quantity
        entries.append((balance_id, quantity))

    balances = {b.pk: b for b in StockBalance.objects.select_for_update().filter(
        pk__in=quantities, location__location_type="Shelf"
    ).select_related("batch__product", "location").order_by("pk")}
    if balances.keys() != quantities.keys():
        raise ValidationError("Select an existing batch on a shelf.")
    for key, balance in balances.items():
        if quantities[key] > balance.saleable_quantity:
            raise ValidationError(
                f"{balance.batch.batch_code} at {balance.location.code} has only "
                f"{balance.saleable_quantity} saleable units. No sale was recorded."
            )

    for index, (key, quantity) in enumerate(entries, 1):
        source = balances[key]
        SaleLine.objects.create(
            sale=sale, line_number=index, batch=source.batch, shelf=source.location,
            sold_quantity=quantity, actual_unit_selling_price=source.batch.product.current_selling_price,
        )
    for key, balance in balances.items():
        balance.on_hand_quantity -= quantities[key]
        balance.save(update_fields=["on_hand_quantity"])
    return sale
