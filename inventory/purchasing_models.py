from django.db import models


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