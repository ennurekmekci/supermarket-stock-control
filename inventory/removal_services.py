# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Stock removal rules (US-12).

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import Employee, StockBalance, StockRemoval


@transaction.atomic
def record_removal(employee, number, balance_id, quantity, reason, damaged_portion=None):
    if not Employee.objects.filter(pk=employee.pk, is_active=True).exists():
        raise PermissionDenied
    quantity = StockRemoval._meta.get_field("removed_quantity").clean(quantity, None)
    reason = StockRemoval._meta.get_field("reason").clean(reason, None)

    # Every unit removed because of damage is a damaged unit.
    if reason == StockRemoval.Reason.DAMAGE and damaged_portion is None:
        damaged_portion = quantity
    if damaged_portion is None:
        raise ValidationError("Enter how many of the removed units were already marked as damaged.")
    damaged_portion = StockRemoval._meta.get_field("damaged_portion").clean(damaged_portion, None)

    stock = StockBalance.objects.select_for_update().filter(pk=balance_id).first()
    if stock is None:
        raise ValidationError("Select an existing batch and location.")
    if StockRemoval.objects.filter(number=number).exists():
        raise ValidationError("This removal has already been confirmed. Stock is unchanged.")

    if quantity > stock.on_hand_quantity:
        raise ValidationError("Quantity exceeds on-hand stock at this location. No removal recorded.")
    if damaged_portion > quantity:
        raise ValidationError("The damaged portion cannot exceed the removed quantity.")
    if damaged_portion > stock.damaged_quantity:
        raise ValidationError("Quantity exceeds the recorded damaged stock. No removal recorded.")
    if reason == StockRemoval.Reason.DAMAGE and damaged_portion != quantity:
        raise ValidationError("A removal for damage can include damaged units only.")
    if reason == StockRemoval.Reason.EXPIRATION and not stock.batch.is_expired:
        raise ValidationError("This batch has not expired. No removal recorded.")
    if quantity - damaged_portion > stock.on_hand_quantity - stock.damaged_quantity:
        raise ValidationError("The damaged portion is too low for the stock at this location.")

    record = StockRemoval.objects.create(
        number=number, employee=employee, batch=stock.batch, location=stock.location,
        removed_quantity=quantity, damaged_portion=damaged_portion, reason=reason,
    )
    stock.on_hand_quantity -= quantity
    stock.damaged_quantity -= damaged_portion
    stock.save(update_fields=["on_hand_quantity", "damaged_quantity"])
    return record
