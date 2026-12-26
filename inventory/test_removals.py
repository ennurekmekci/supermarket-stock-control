# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-12 tests.

import uuid
from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (Category, Employee, Product, ProductBatch, Sale,
                     StockBalance, StockLocation, StockRemoval)
from .removal_services import record_removal


class RemovalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = Employee.objects.create_user(username="worker", employee_number="W01", full_name="Worker")
        product = Product.objects.create(
            category=Category.objects.create(code="D", name="Dairy", description="Dairy"),
            barcode="001", name="Milk", current_selling_price=40, minimum_stock_level=2,
            unit_of_measure="pieces", requires_expiration_tracking=True)
        today = timezone.localdate()
        cls.fresh = ProductBatch.objects.create(product=product, batch_code="FRESH",
                                                expiration_date=today + timedelta(days=3))
        cls.old = ProductBatch.objects.create(product=product, batch_code="OLD",
                                              expiration_date=today - timedelta(days=1))
        cls.shelf = StockLocation.objects.create(code="S", name="Shelf", location_type="Shelf")
        cls.stock = StockBalance.objects.create(batch=cls.fresh, location=cls.shelf,
                                                on_hand_quantity=10, damaged_quantity=4)
        cls.expired = StockBalance.objects.create(batch=cls.old, location=cls.shelf,
                                                  on_hand_quantity=8, damaged_quantity=3)
        cls.url = reverse("removals")

    def remove(self, stock, quantity, reason, portion=None):
        return record_removal(self.user, uuid.uuid4(), stock.pk, quantity, reason, portion)

    def check_stock(self, stock, on_hand, damaged):
        stock.refresh_from_db()
        self.assertEqual((stock.on_hand_quantity, stock.damaged_quantity), (on_hand, damaged))

    def check_rejected(self, *args):
        with self.assertRaises(ValidationError):
            self.remove(*args)
        self.assertFalse(StockRemoval.objects.exists())
        self.check_stock(self.stock, 10, 4)
        self.check_stock(self.expired, 8, 3)

    def test_removal_details_are_recorded(self):
        item = self.remove(self.stock, 3, "Damage")
        self.assertTrue(item.number and item.completed_at)
        self.assertEqual((item.employee, item.batch, item.location), (self.user, self.fresh, self.shelf))
        self.assertEqual((item.removed_quantity, item.damaged_portion, item.reason), (3, 3, "Damage"))

    def test_damage_removal_reduces_both_quantities(self):
        self.remove(self.stock, 3, "Damage")
        self.check_stock(self.stock, 7, 1)
        self.assertEqual(self.stock.saleable_quantity, 6)

    def test_damage_removal_limited_to_damaged_units(self):
        self.check_rejected(self.stock, 5, "Damage")
        self.check_rejected(self.stock, 3, "Damage", 1)

    def test_quantity_cannot_exceed_on_hand(self):
        self.check_rejected(self.expired, 9, "Expiration", 3)

    def test_invalid_values_are_rejected(self):
        for args in [(0, "Damage"), (-1, "Damage"), (1, "Lost"), (2, "Expiration", -1),
                     (2, "Expiration", 3), (2, "Expiration")]:
            with self.subTest(args=args):
                self.check_rejected(self.expired, *args)

    def test_expiration_removal_requires_expired_batch(self):
        self.check_rejected(self.stock, 2, "Expiration", 0)
        ProductBatch.objects.filter(pk=self.fresh.pk).update(expiration_date=timezone.localdate())
        self.check_rejected(self.stock, 2, "Expiration", 0)

    def test_expired_damaged_units_are_not_deducted_twice(self):
        self.remove(self.expired, 5, "Expiration", 2)
        self.check_stock(self.expired, 3, 1)
        self.remove(self.expired, 3, "Expiration", 1)
        self.check_stock(self.expired, 0, 0)

    def test_damaged_portion_must_match_remaining_stock(self):
        # Only 5 of the 8 units are undamaged, so removing 7 includes at least 2 damaged units.
        self.check_rejected(self.expired, 7, "Expiration", 1)

    def test_expired_stock_remains_until_removed(self):
        self.assertEqual(self.expired.saleable_quantity, 0)
        self.check_stock(self.expired, 8, 3)

    def test_removals_are_separate_from_sales(self):
        self.remove(self.stock, 1, "Damage")
        self.assertEqual(StockRemoval.objects.count(), 1)
        self.assertFalse(Sale.objects.exists())

    def test_access(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        Employee.objects.update(is_active=False)
        with self.assertRaises(PermissionDenied):
            self.remove(self.stock, 1, "Damage")

    def test_form_and_repeated_confirmation(self):
        self.client.force_login(self.user)
        page = self.client.get(self.url)
        data = dict(number=page.context["form"]["number"].value(), stock=self.expired.pk,
                    quantity="8", reason="Expiration", damaged_portion="3")
        self.assertContains(self.client.post(self.url, data, follow=True), "Stock updated")
        self.assertContains(self.client.post(self.url, data), "already been confirmed")
        self.assertEqual(StockRemoval.objects.count(), 1)
        self.check_stock(self.expired, 0, 0)
