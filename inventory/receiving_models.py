# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Goods receipt models (US-08).

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


def generate_receipt_number():
    return f"GR-{uuid.uuid4().hex}"


class GoodsReceipt(models.Model):
    receipt_number = models.CharField(
        max_length=50,
        unique=True,
        default=generate_receipt_number,
        editable=False,
    )
    order = models.ForeignKey(
        "inventory.PurchaseOrder",
        on_delete=models.PROTECT,
        related_name="receipts",
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    @property
    def is_confirmed(self):
        return self.confirmed_at is not None

    def __str__(self):
        return self.receipt_number


class GoodsReceiptLine(models.Model):
    receipt = models.ForeignKey(
        GoodsReceipt,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    order_line = models.ForeignKey(
        "inventory.PurchaseOrderLine",
        on_delete=models.PROTECT,
        related_name="receipt_lines",
    )
    batch = models.ForeignKey(
        "inventory.ProductBatch",
        on_delete=models.PROTECT,
        related_name="receipt_lines",
    )
    location = models.ForeignKey(
        "inventory.StockLocation",
        on_delete=models.PROTECT,
        related_name="receipt_lines",
    )
    accepted_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    actual_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(accepted_quantity__gt=0),
                name="receipt_accepted_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(actual_unit_price__gte=0),
                name="receipt_actual_price_nonnegative",
            ),
        ]

    def clean(self):
        super().clean()
        errors = {}

        if self.receipt_id and self.order_line_id:
            if self.order_line.order_id != self.receipt.order_id:
                errors["order_line"] = (
                    "The order line must belong to this receipt's order."
                )

        if self.batch_id and self.order_line_id:
            if self.batch.product_id != self.order_line.product_id:
                errors["batch"] = (
                    "The batch must belong to the ordered product."
                )

        if self.location_id:
            if self.location.location_type != "Storage":
                errors["location"] = (
                    "Deliveries can only be received into a Storage location."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f"{self.receipt.receipt_number} / "
            f"order line {self.order_line.line_number}"
        )