# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Replenishment task and transfer models (US-09).

import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def quantity(minimum="0.001"):
    return models.DecimalField(max_digits=12, decimal_places=3,
                               validators=[MinValueValidator(Decimal(minimum))])


class ShelfStockRule(models.Model):
    product = models.ForeignKey("inventory.Product", on_delete=models.PROTECT)
    shelf = models.ForeignKey("inventory.StockLocation", on_delete=models.PROTECT)
    minimum = quantity("0")
    target = quantity()
    shortage = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0"),
                                   validators=[MinValueValidator(Decimal("0"))])

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["product", "shelf"], name="one_rule_per_shelf_product"),
            models.CheckConstraint(condition=models.Q(minimum__gte=0, target__gt=models.F("minimum")),
                                   name="valid_shelf_thresholds"),
        ]


class ReplenishmentTask(models.Model):
    class Status(models.TextChoices):
        PENDING = "Pending"
        ACTIVE = "In Progress"
        COMPLETED = "Completed"
        CANCELLED = "Cancelled"

    number = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey("inventory.Employee", on_delete=models.PROTECT, null=True,
                                   related_name="created_replenishments")
    creation_source = models.CharField(max_length=20, default="Employee")
    assigned_to = models.ForeignKey("inventory.Employee", on_delete=models.PROTECT,
                                    related_name="assigned_replenishments", null=True)
    rule = models.ForeignKey(ShelfStockRule, on_delete=models.PROTECT)
    source = models.ForeignKey("inventory.StockBalance", on_delete=models.PROTECT)
    planned = quantity()
    priority = models.CharField(max_length=10, default="Normal")
    reason = models.CharField(max_length=200)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)

    @property
    def remaining(self):
        return self.planned - sum(t.amount for t in self.transfers.all())

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(planned__gt=0), name="positive_transfer_plan"),
            models.CheckConstraint(condition=~models.Q(status="In Progress") |
                                   models.Q(assigned_to__isnull=False), name="assigned_active_task"),
        ]


class StockTransfer(models.Model):
    # The task fixes the batch, storage location and destination shelf.
    number = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    task = models.ForeignKey(ReplenishmentTask, related_name="transfers", on_delete=models.PROTECT)
    employee = models.ForeignKey("inventory.Employee", on_delete=models.PROTECT)
    completed_at = models.DateTimeField(default=timezone.now)
    amount = quantity()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="positive_transfer_amount"),
        ]
