# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-11 tests.

import uuid
from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (Category, Employee, Product, ProductBatch, DamageRecord,
                     StockBalance, StockLocation)
from .sale_services import record_sale
from .damage_services import record_damage
from .transfer_services import plan, confirm


class DamageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = Employee.objects.create_user(username="worker", employee_number="W01", full_name="Worker")
        product = Product.objects.create(category=Category.objects.create(code="D", name="Dairy"),
            barcode="001", name="Milk", current_selling_price=40, minimum_stock_level=2,
            unit_of_measure="pieces", requires_expiration_tracking=True)
        cls.batch = ProductBatch.objects.create(product=product, batch_code="B",
            expiration_date=timezone.localdate() + timedelta(days=3))
        cls.store = StockLocation.objects.create(code="A", name="Store", location_type="Storage")
        cls.shelf = StockLocation.objects.create(code="B", name="Shelf", location_type="Shelf")
        cls.stock = StockBalance.objects.create(batch=cls.batch, location=cls.shelf,
                                                on_hand_quantity=7)
        cls.source = StockBalance.objects.create(batch=cls.batch, location=cls.store,
                                                 on_hand_quantity=15)
        cls.url = reverse("damage")

    def mark(self, amount, reason="Leak"):
        return record_damage(self.user, uuid.uuid4(), self.stock.pk, amount, reason)

    def check_stock(self, damaged):
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.on_hand_quantity, 7)
        self.assertEqual(self.stock.damaged_quantity, damaged)
        self.assertEqual(self.stock.saleable_quantity, 7 - damaged)
        self.source.refresh_from_db()
        self.assertEqual(self.source.damaged_quantity, 0)

    def test_trace_and_location(self):
        entry = self.mark(2)
        self.assertTrue(entry.number and entry.recorded_at)
        self.assertEqual((entry.employee, entry.batch, entry.location), (self.user, self.batch, self.shelf))
        self.assertEqual((entry.quantity, entry.reason), (2, "Leak"))
        self.check_stock(2)

    def test_limit_and_rollback(self):
        self.mark(2)
        with self.assertRaises(ValidationError):
            self.mark(6)
        self.assertEqual(DamageRecord.objects.count(), 1)
        self.check_stock(2)
        self.mark(5)
        self.check_stock(7)

    def test_invalid_inputs(self):
        for value, reason in [(0, "x"), (-1, "x"), ("0.0001", "x"), (1, "  ")]:
            with self.assertRaises(ValidationError):
                self.mark(value, reason)
        self.assertFalse(DamageRecord.objects.exists())
        self.check_stock(0)

    def test_sale_excludes_damage(self):
        self.mark(2)
        with self.assertRaises(ValidationError):
            record_sale(self.user, uuid.uuid4(), [(self.stock.pk, 6)])
        self.check_stock(2)

    def test_transfer_rechecks_damage(self):
        task = plan(self.user, self.source, self.shelf, 10, "Refill", 2, 12)
        record_damage(self.user, uuid.uuid4(), self.source.pk, 6, "Leak")
        with self.assertRaises(ValidationError):
            confirm(self.user, task.pk, uuid.uuid4(), 10)
        self.source.refresh_from_db()
        self.assertEqual(self.source.saleable_quantity, 9)
        self.assertEqual(self.source.on_hand_quantity, 15)

    def test_planning_excludes_damage(self):
        record_damage(self.user, uuid.uuid4(), self.source.pk, 6, "Leak")
        with self.assertRaises(ValidationError):
            plan(self.user, self.source, self.shelf, 10, "Refill", 2, 12)

    def test_expired_units_remain_unsaleable(self):
        ProductBatch.objects.update(expiration_date=timezone.localdate() - timedelta(days=1))
        self.mark(2)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.saleable_quantity, 0)
        self.assertEqual(self.stock.on_hand_quantity, 7)

    def test_access(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        Employee.objects.update(is_active=False)
        with self.assertRaises(PermissionDenied):
            self.mark(1)

    def test_form_and_repeat_confirmation(self):
        self.client.force_login(self.user)
        page = self.client.get(self.url)
        data = dict(number=page.context["form"]["number"].value(), stock=self.stock.pk,
                    quantity="2", reason="Cracked bottle")
        self.assertContains(self.client.post(self.url, data, follow=True), "Cracked bottle")
        self.assertContains(self.client.post(self.url, data), "already been confirmed")
        self.assertEqual(DamageRecord.objects.count(), 1)
        self.check_stock(2)
