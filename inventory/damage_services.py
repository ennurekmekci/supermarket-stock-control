# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Damage recording rules (US-11).

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import DamageRecord, Employee, StockBalance


@transaction.atomic
def record_damage(employee, number, balance_id, quantity, reason):
    if not Employee.objects.filter(pk=employee.pk, is_active=True).exists():
        raise PermissionDenied
    quantity = DamageRecord._meta.get_field("quantity").clean(quantity, None)
    reason = DamageRecord._meta.get_field("reason").clean((reason or "").strip(), None)
    stock = StockBalance.objects.select_for_update().filter(pk=balance_id).first()
    if stock is None:
        raise ValidationError("Select an existing batch and location.")

    record, created = DamageRecord.objects.get_or_create(
        number=number, defaults=dict(employee=employee, batch=stock.batch,
                                     location=stock.location, quantity=quantity, reason=reason))
    if not created:
        raise ValidationError("This damage record has already been confirmed.")

    # Expired units are still physically present until removal.
    if quantity > stock.on_hand_quantity - stock.damaged_quantity:
        raise ValidationError("Quantity exceeds undamaged stock at this location. No damage recorded.")
    stock.damaged_quantity += quantity
    stock.save(update_fields=["damaged_quantity"])
    return record
