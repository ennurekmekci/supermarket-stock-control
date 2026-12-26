# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Stock location, batch and balance models.

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class StockLocation(models.Model):
    class LocationType(models.TextChoices):
        STORAGE = "Storage", "Storage"
        SHELF = "Shelf", "Shelf"

    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    location_type = models.CharField(
        max_length=10,
        choices=LocationType.choices,
    )

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class ProductBatch(models.Model):
    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.PROTECT,
        related_name="batches",
    )
    batch_code = models.CharField(max_length=50)
    expiration_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["product__name", "batch_code", "pk"]
        verbose_name_plural = "product batches"

    def clean(self):
        super().clean()

        if (
            self.product_id
            and self.product.requires_expiration_tracking
            and self.expiration_date is None
        ):
            raise ValidationError(
                {
                    "expiration_date": (
                        "An expiration date is required for this product."
                    )
                }
            )

    @property
    def is_expired(self):
        return (
            self.expiration_date is not None
            and self.expiration_date < timezone.localdate()
        )

    def __str__(self):
        return f"{self.product.barcode} - {self.batch_code}"


class StockBalance(models.Model):
    batch = models.ForeignKey(
        ProductBatch,
        on_delete=models.PROTECT,
        related_name="balances",
    )
    location = models.ForeignKey(
        StockLocation,
        on_delete=models.PROTECT,
        related_name="balances",
    )
    on_hand_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    damaged_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        ordering = [
            "batch__product__name",
            "batch__batch_code",
            "location__code",
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["batch", "location"],
                name="unique_batch_location_balance",
            ),
            models.CheckConstraint(
                condition=models.Q(on_hand_quantity__gte=0),
                name="balance_on_hand_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(damaged_quantity__gte=0),
                name="balance_damaged_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    damaged_quantity__lte=models.F("on_hand_quantity")
                ),
                name="balance_damage_within_on_hand",
            ),
        ]

    @property
    def saleable_quantity(self):
        if self.batch.is_expired:
            return Decimal("0")
        return self.on_hand_quantity - self.damaged_quantity

    def __str__(self):
        return f"{self.batch} @ {self.location.code}"