from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class DamageRecord(models.Model):
    number = models.UUIDField(unique=True, editable=False)
    recorded_at = models.DateTimeField(default=timezone.now, editable=False)
    employee = models.ForeignKey("Employee", on_delete=models.PROTECT)
    batch = models.ForeignKey("ProductBatch", on_delete=models.PROTECT)
    location = models.ForeignKey("StockLocation", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=3,
                                   validators=[MinValueValidator(Decimal("0.001"))])
    reason = models.CharField(max_length=250)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0),
                                   name="damage_quantity_positive"),
        ]
