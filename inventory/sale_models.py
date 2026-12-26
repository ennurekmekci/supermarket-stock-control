# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Sale models (US-10).

from django.db import models
from django.utils import timezone


class Sale(models.Model):
    number = models.UUIDField(unique=True, editable=False)
    completed_at = models.DateTimeField(default=timezone.now)
    employee = models.ForeignKey("Employee", on_delete=models.PROTECT)

    @property
    def total_amount(self):
        return sum(line.line_total for line in self.lines.all())


class SaleLine(models.Model):
    sale = models.ForeignKey(Sale, related_name="lines", on_delete=models.PROTECT)
    line_number = models.PositiveIntegerField()
    batch = models.ForeignKey("ProductBatch", on_delete=models.PROTECT)
    shelf = models.ForeignKey("StockLocation", on_delete=models.PROTECT)
    sold_quantity = models.DecimalField(max_digits=12, decimal_places=3)
    actual_unit_selling_price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["line_number"]
        constraints = [
            models.UniqueConstraint(fields=["sale", "line_number"], name="unique_sale_line"),
            models.CheckConstraint(condition=models.Q(sold_quantity__gt=0), name="positive_sale_quantity"),
            models.CheckConstraint(condition=models.Q(actual_unit_selling_price__gte=0), name="sale_price_nonnegative"),
        ]

    @property
    def line_total(self):
        return self.sold_quantity * self.actual_unit_selling_price
