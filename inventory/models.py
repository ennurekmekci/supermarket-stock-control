from django.contrib.auth.models import AbstractUser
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