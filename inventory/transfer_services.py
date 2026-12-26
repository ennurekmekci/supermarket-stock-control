# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Shelf transfer rules (US-09).

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from .models import (Employee, ReplenishmentTask, ShelfStockRule, StockBalance,
                     StockLocation, StockTransfer)


def active(employee):
    if not Employee.objects.filter(pk=employee.pk, is_active=True).exists():
        raise PermissionDenied


def validate_route(source, shelf):
    if (source.location.location_type != "Storage" or shelf.location_type != "Shelf"
            or source.location_id == shelf.pk):
        raise ValidationError("Select a storage source and a different destination shelf.")


@transaction.atomic
def plan(employee, source, shelf, planned, reason, minimum=None, target=None):
    active(employee)
    source = StockBalance.objects.select_for_update().get(pk=source.pk)
    shelf = StockLocation.objects.get(pk=shelf.pk)
    validate_route(source, shelf)
    reserved = sum(t.remaining for t in ReplenishmentTask.objects.filter(
        source=source, status__in=["Pending", "In Progress"]))
    if planned <= 0 or planned > source.saleable_quantity - reserved:
        raise ValidationError("Quantity exceeds unallocated saleable stock or is not positive.")
    rule = ShelfStockRule.objects.filter(product=source.batch.product, shelf=shelf).first()
    if not rule:
        if minimum is None or target is None or not 0 <= minimum < target:
            raise ValidationError("For a new shelf rule, enter 0 ≤ minimum < target.")
        rule = ShelfStockRule(product=source.batch.product, shelf=shelf, minimum=minimum, target=target)
        rule.full_clean()
        rule.save()
    elif ((minimum is not None and minimum != rule.minimum)
          or (target is not None and target != rule.target)):
        raise ValidationError("This shelf already has a rule. Leave both thresholds blank.")
    task = ReplenishmentTask(source=source, rule=rule, created_by=employee, assigned_to=employee,
                             planned=planned, reason=reason)
    task.full_clean()
    task.save()
    return task


@transaction.atomic
def confirm(employee, task_id, number, amount):
    active(employee)
    task = ReplenishmentTask.objects.select_for_update().get(pk=task_id)
    previous = StockTransfer.objects.filter(number=number).first()
    if previous:
        if (previous.task_id, previous.employee_id, previous.amount) == (task.pk, employee.pk, amount):
            return previous
        raise ValidationError("Transfer number already used.")
    if task.status not in ("Pending", "In Progress") or task.assigned_to_id != employee.pk:
        raise ValidationError("Select an open task assigned to you.")
    source = StockBalance.objects.select_for_update().get(pk=task.source_id)
    rule = task.rule
    validate_route(source, rule.shelf)
    if source.batch.product_id != rule.product_id:
        raise ValidationError("Batch does not match the shelf rule.")
    remaining = task.remaining
    if amount <= 0 or amount > min(remaining, source.saleable_quantity):
        raise ValidationError("Check the remaining task quantity and saleable stock.")
    transfer = StockTransfer(number=number, employee=employee, task=task, amount=amount)
    transfer.full_clean()
    transfer.save()
    destination, _ = StockBalance.objects.select_for_update().get_or_create(
        batch=source.batch, location=rule.shelf)
    source.on_hand_quantity -= amount
    destination.on_hand_quantity += amount
    for balance in (source, destination):
        balance.full_clean()
        balance.save(update_fields=["on_hand_quantity"])
    task.status = "Completed" if amount == remaining else "In Progress"
    task.save(update_fields=["status"])
    return transfer
