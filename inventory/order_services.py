# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Purchase order rules (US-06, US-07).

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Employee, PurchaseOrder, PurchaseOrderLine


def _active_employee(actor, manager_required=False):
    if not actor or not actor.is_authenticated:
        raise PermissionDenied("Employee login is required.")

    employee = Employee.objects.filter(
        pk=actor.pk,
        is_active=True,
    ).first()

    if employee is None:
        raise PermissionDenied("An active employee account is required.")

    if manager_required and employee.role != Employee.Role.MANAGER:
        raise PermissionDenied("Only an active Manager can approve orders.")

    return employee


def _locked_order(order_id):
    return PurchaseOrder.objects.select_for_update().get(pk=order_id)


def _replace_lines(order, line_data):
    line_data = list(line_data)

    if not line_data:
        raise ValidationError("An order must contain at least one line.")

    order.lines.all().delete()

    for number, data in enumerate(line_data, start=1):
        line = PurchaseOrderLine(
            order=order,
            line_number=number,
            product=data["product"],
            ordered_quantity=data["ordered_quantity"],
            agreed_unit_price=data["agreed_unit_price"],
        )
        line.full_clean()
        line.save()


@transaction.atomic
def create_order(*, actor, supplier, lines):
    employee = _active_employee(actor)

    order = PurchaseOrder(
        supplier=supplier,
        created_by=employee,
        creation_source=PurchaseOrder.CreationSource.EMPLOYEE,
        status=PurchaseOrder.Status.DRAFT,
    )
    order.full_clean()
    order.save()

    _replace_lines(order, lines)
    return order


@transaction.atomic
def update_order(*, actor, order_id, supplier, lines):
    _active_employee(actor)
    order = _locked_order(order_id)

    if order.status not in (
        PurchaseOrder.Status.DRAFT,
        PurchaseOrder.Status.APPROVED,
    ):
        raise ValidationError(
            "Only Draft or Approved orders can be edited."
        )

    order.supplier = supplier
    order.status = PurchaseOrder.Status.DRAFT
    order.approved_by = None
    order.approved_at = None
    order.sent_at = None

    order.full_clean()
    order.save()

    _replace_lines(order, lines)
    return order


@transaction.atomic
def approve_order(*, actor, order_id):
    employee = _active_employee(actor, manager_required=True)
    order = _locked_order(order_id)

    if order.status != PurchaseOrder.Status.DRAFT:
        raise ValidationError("Only a Draft order can be approved.")

    lines = list(order.lines.select_related("product"))

    if not lines:
        raise ValidationError("An order must contain at least one line.")

    for line in lines:
        line.full_clean()

    order.approved_by = employee
    order.approved_at = timezone.now()
    order.status = PurchaseOrder.Status.APPROVED
    order.full_clean()
    order.save()

    return order


@transaction.atomic
def send_order(*, actor, order_id):
    _active_employee(actor)
    order = _locked_order(order_id)

    if order.status != PurchaseOrder.Status.APPROVED:
        raise ValidationError(
            "Only an Approved order can be recorded as Sent."
        )

    if not order.approved_by_id or not order.approved_at:
        raise ValidationError("The order must have recorded approval.")

    order.status = PurchaseOrder.Status.SENT
    order.sent_at = timezone.now()
    order.full_clean()
    order.save()

    return order


@transaction.atomic
def cancel_order(*, actor, order_id):
    _active_employee(actor)
    order = _locked_order(order_id)

    if order.status not in (
        PurchaseOrder.Status.DRAFT,
        PurchaseOrder.Status.APPROVED,
    ):
        raise ValidationError(
            "Only unsent Draft or Approved orders can be cancelled."
        )

    order.status = PurchaseOrder.Status.CANCELLED
    order.full_clean()
    order.save()

    return order