# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Employee administration.

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Employee


@admin.register(Employee)
class EmployeeAdmin(UserAdmin):
    list_display = (
        "username",
        "employee_number",
        "full_name",
        "role",
        "is_active",
    )

    list_filter = (
        "role",
        "is_active",
        "is_staff",
        "is_superuser",
    )

    search_fields = (
        "username",
        "employee_number",
        "full_name",
    )

    fieldsets = UserAdmin.fieldsets + (
        (
            "Employee information",
            {
                "fields": (
                    "employee_number",
                    "full_name",
                    "role",
                ),
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Employee information",
            {
                "fields": (
                    "employee_number",
                    "full_name",
                    "role",
                ),
            },
        ),
    )