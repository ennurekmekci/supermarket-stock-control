# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Employee, category and product models.

from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from django.db import models


class Employee(AbstractUser):
    class Role(models.TextChoices):
        STAFF = "Staff", "Staff"
        MANAGER = "Manager", "Manager"

    employee_number = models.CharField(max_length=30, unique=True)
    full_name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.STAFF,
    )

    REQUIRED_FIELDS = ["employee_number", "full_name"]

    def __str__(self):
        return f"{self.employee_number} - {self.full_name}"


class Category(models.Model):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField()

    class Meta:
        ordering = ["code"]
        verbose_name_plural = "categories"

    def __str__(self):
        return f"{self.code} - {self.name}"


class Product(models.Model):
    barcode = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=150)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    unit_of_measure = models.CharField(
        max_length=30,
        help_text="For example: pieces or kilograms.",
    )
    current_selling_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    minimum_stock_level = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0"))],
    )
    requires_expiration_tracking = models.BooleanField(default=False)

    class Meta:
        ordering = ["name", "barcode"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(current_selling_price__gte=0),
                name="product_price_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(minimum_stock_level__gte=0),
                name="product_min_stock_nonnegative",
            ),
        ]

    def __str__(self):
        return f"{self.barcode} - {self.name}"

from .stock_models import ProductBatch, StockBalance, StockLocation
from .purchasing_models import PurchaseOrder, PurchaseOrderLine, Supplier
from .receiving_models import GoodsReceipt, GoodsReceiptLine
from .transfer_models import ReplenishmentTask, ShelfStockRule, StockTransfer
from .sale_models import Sale, SaleLine
from .damage_models import DamageRecord
from .removal_models import StockRemoval
