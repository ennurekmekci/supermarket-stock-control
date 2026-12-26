# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Goods receiving rules (US-08).

from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    GoodsReceipt,
    GoodsReceiptLine,
    ProductBatch,
    PurchaseOrder,
    StockBalance,
    StockLocation,
)
from .order_services import _active_employee


RECEIVABLE_STATUSES = (
    PurchaseOrder.Status.SENT,
    PurchaseOrder.Status.PARTIALLY_RECEIVED,
)


def received_quantity(order_line):
    total = order_line.receipt_lines.filter(
        receipt__confirmed_at__isnull=False,
    ).aggregate(total=Sum("accepted_quantity"))["total"]

    return total if total is not None else Decimal("0.000")


def outstanding_quantity(order_line):
    return order_line.ordered_quantity - received_quantity(order_line)


def _check_order_status(order):
    if order.status not in RECEIVABLE_STATUSES:
        raise ValidationError(
            "Deliveries require a Sent or Partially Received order."
        )


def _validate_receipt_lines(order, lines):
    if not lines:
        raise ValidationError("A receipt must contain at least one line.")

    quantities = defaultdict(lambda: Decimal("0.000"))

    for line in lines:
        line.full_clean()
        line.batch.full_clean()

        if line.order_line.order_id != order.pk:
            raise ValidationError(
                "Every receipt line must belong to this purchase order."
            )

        if line.batch.is_expired:
            raise ValidationError(
                "Expired units cannot be accepted into stock."
            )

        quantities[line.order_line_id] += line.accepted_quantity

    for order_line_id, quantity in quantities.items():
        order_line = order.lines.get(pk=order_line_id)

        if quantity > outstanding_quantity(order_line):
            raise ValidationError(
                f"Accepted quantity exceeds the outstanding quantity "
                f"for order line {order_line.line_number}."
            )


@transaction.atomic
def create_receipt(*, actor, order_id, lines):
    employee = _active_employee(actor)
    order = PurchaseOrder.objects.select_for_update().get(pk=order_id)
    _check_order_status(order)

    line_data = list(lines)

    if not line_data:
        raise ValidationError("A receipt must contain at least one line.")

    receipt = GoodsReceipt(
        order=order,
        received_by=employee,
    )
    receipt.full_clean()
    receipt.save()

    receipt_lines = []

    for data in line_data:
        if data.get("is_damaged", False):
            raise ValidationError(
                "Damaged units cannot be accepted. "
                "Enter only the undamaged accepted quantity."
            )

        supplied_order_line = data["order_line"]
        order_line = order.lines.select_related("product").filter(
            pk=supplied_order_line.pk,
        ).first()

        if order_line is None:
            raise ValidationError(
                "The selected order line does not belong to this order."
            )

        location = StockLocation.objects.filter(
            pk=data["location"].pk,
        ).first()

        if location is None:
            raise ValidationError("Select an existing receiving location.")

        batch_code = str(data.get("batch_code", "")).strip()

        if not batch_code:
            raise ValidationError("A batch code is required.")

        expiration_date = data.get("expiration_date")

        matching_batches = ProductBatch.objects.filter(
            product=order_line.product,
            batch_code=batch_code,
        )

        if matching_batches.count() > 1:
            raise ValidationError(
                "Multiple batches have this code for the product. "
                "Use a distinct batch code."
            )

        batch = matching_batches.first()

        if batch is None:
            batch = ProductBatch(
                product=order_line.product,
                batch_code=batch_code,
                expiration_date=expiration_date,
            )
            batch.full_clean()

            if batch.is_expired:
                raise ValidationError(
                    "Expired units cannot be accepted into stock."
                )

            batch.save()
        elif batch.expiration_date != expiration_date:
            raise ValidationError(
                "The expiration date must match the existing batch."
            )

        line = GoodsReceiptLine(
            receipt=receipt,
            order_line=order_line,
            batch=batch,
            location=location,
            accepted_quantity=data["accepted_quantity"],
            actual_unit_price=data["actual_unit_price"],
        )
        line.full_clean()
        receipt_lines.append(line)

    _validate_receipt_lines(order, receipt_lines)

    for line in receipt_lines:
        line.save()

    return receipt


@transaction.atomic
def confirm_receipt(*, actor, receipt_id):
    _active_employee(actor)

    order_id = GoodsReceipt.objects.values_list(
        "order_id", flat=True
    ).get(pk=receipt_id)

    order = PurchaseOrder.objects.select_for_update().get(pk=order_id)
    receipt = GoodsReceipt.objects.select_for_update().get(pk=receipt_id)

    if receipt.is_confirmed:
        raise ValidationError(
            "This receipt has already been confirmed. "
            "Stock was not added again."
        )

    _check_order_status(order)

    lines = list(
        receipt.lines.select_related(
            "order_line",
            "batch__product",
            "location",
        )
    )
    _validate_receipt_lines(order, lines)

    confirmed_at = timezone.now()

    claimed = GoodsReceipt.objects.filter(
        pk=receipt.pk,
        confirmed_at__isnull=True,
    ).update(confirmed_at=confirmed_at)

    if claimed != 1:
        raise ValidationError("This receipt has already been confirmed.")

    for line in lines:
        balance, _ = StockBalance.objects.select_for_update().get_or_create(
            batch=line.batch,
            location=line.location,
            defaults={
                "on_hand_quantity": Decimal("0.000"),
                "damaged_quantity": Decimal("0.000"),
            },
        )
        balance.on_hand_quantity += line.accepted_quantity
        balance.full_clean()
        balance.save()

    all_received = all(
        outstanding_quantity(order_line) == Decimal("0.000")
        for order_line in order.lines.all()
    )

    order.status = (
        PurchaseOrder.Status.COMPLETED
        if all_received
        else PurchaseOrder.Status.PARTIALLY_RECEIVED
    )
    order.save(update_fields=["status"])

    receipt.confirmed_at = confirmed_at
    return receipt