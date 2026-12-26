# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Stock removal model (US-12).

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class StockRemoval(models.Model):
    class Reason(models.TextChoices):
        DAMAGE = "Damage", "Damage"
        EXPIRATION = "Expiration", "Expiration"

    number = models.UUIDField(unique=True, editable=False)
    completed_at = models.DateTimeField(default=timezone.now, editable=False)
    employee = models.ForeignKey("Employee", on_delete=models.PROTECT)
    batch = models.ForeignKey("ProductBatch", on_delete=models.PROTECT)
    location = models.ForeignKey("StockLocation", on_delete=models.PROTECT)
    removed_quantity = models.DecimalField(
        max_digits=12, decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    damaged_portion = models.DecimalField(
        max_digits=12, decimal_places=3,
        validators=[MinValueValidator(Decimal("0"))],
    )
    reason = models.CharField(max_length=10, choices=Reason.choices)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(removed_quantity__gt=0),
                name="removal_quantity_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(damaged_portion__gte=0)
                & models.Q(damaged_portion__lte=models.F("removed_quantity")),
                name="removal_damaged_portion_valid",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason="Damage")
                | models.Q(damaged_portion=models.F("removed_quantity")),
                name="damage_removal_fully_damaged",
            ),
        ]

    def __str__(self):
        return str(self.number)
