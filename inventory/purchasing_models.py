# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Supplier and purchase order models (US-05 to US-07).

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


def generate_order_number():
    return f"PO-{uuid.uuid4().hex}"


class Supplier(models.Model):
    code = models.CharField(max_length=30, unique=True)
    business_name = models.CharField(max_length=150)
    contact_phone = models.CharField(max_length=30)
    email = models.EmailField()

    products = models.ManyToManyField(
        "inventory.Product",
        related_name="suppliers",
        blank=True,
    )

    class Meta:
        ordering = ["business_name", "code"]

    def __str__(self):
        return f"{self.code} - {self.business_name}"


class PurchaseOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "Draft", "Draft"
        APPROVED = "Approved", "Approved"
        SENT = "Sent", "Sent"
        PARTIALLY_RECEIVED = "Partially Received", "Partially Received"
        COMPLETED = "Completed", "Completed"
        CANCELLED = "Cancelled", "Cancelled"

    class CreationSource(models.TextChoices):
        EMPLOYEE = "Employee", "Employee"
        AI_AGENT = "AI agent", "AI agent"

    order_number = models.CharField(
        max_length=50,
        unique=True,
        default=generate_order_number,
        editable=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    creation_source = models.CharField(
        max_length=10,
        choices=CreationSource.choices,
        default=CreationSource.EMPLOYEE,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_purchase_orders",
        null=True,
        blank=True,
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approved_purchase_orders",
        null=True,
        blank=True,
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def clean(self):
        super().clean()

        if (
            self.creation_source == self.CreationSource.EMPLOYEE
            and not self.created_by_id
        ):
            raise ValidationError(
                {"created_by": "Employee-created orders require a creator."}
            )

        if (
            self.creation_source == self.CreationSource.AI_AGENT
            and self.created_by_id
        ):
            raise ValidationError(
                {"created_by": "An AI agent is not an employee creator."}
            )

    def __str__(self):
        return self.order_number


class PurchaseOrderLine(models.Model):
    order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name="lines",
    )
    line_number = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.PROTECT,
        related_name="purchase_order_lines",
    )
    ordered_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    agreed_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        ordering = ["line_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["order", "line_number"],
                name="unique_order_line_number",
            ),
            models.CheckConstraint(
                condition=models.Q(line_number__gte=1),
                name="order_line_number_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(ordered_quantity__gt=0),
                name="order_line_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(agreed_unit_price__gte=0),
                name="order_line_price_nonnegative",
            ),
        ]

    def clean(self):
        super().clean()

        if self.order_id and self.product_id:
            if not self.order.supplier.products.filter(
                pk=self.product_id
            ).exists():
                raise ValidationError(
                    {
                        "product": (
                            "The selected supplier does not supply this product."
                        )
                    }
                )

    def __str__(self):
        return f"{self.order.order_number} / {self.line_number}"