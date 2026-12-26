# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-09 tests.

import uuid
from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (Category, Employee, Product, ProductBatch, ReplenishmentTask,
                     StockBalance, StockLocation, StockTransfer)
from .transfer_services import confirm, plan


class TransferTests(TestCase):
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
        cls.source = StockBalance.objects.create(batch=cls.batch, location=cls.store,
                                                 on_hand_quantity=25, damaged_quantity=5)
        cls.url = reverse("transfers")

    def task(self):
        return plan(self.user, self.source, self.shelf, 10, "Restock", 2, 12)

    def balances(self, storage, shelf):
        self.source.refresh_from_db()
        self.assertEqual(self.source.on_hand_quantity, storage)
        self.assertEqual(self.source.damaged_quantity, 5)
        self.assertEqual(sum(b.on_hand_quantity for b in StockBalance.objects.filter(
            batch=self.batch, location=self.shelf)), shelf)
        self.assertEqual(storage + shelf, 25)

    def test_partial_then_complete(self):
        task = self.task()
        self.balances(25, 0)
        for amount, left, status in [(4, 6, "In Progress"), (6, 0, "Completed")]:
            record = confirm(self.user, task.pk, uuid.uuid4(), amount)
            task.refresh_from_db()
            self.assertEqual(record.employee, self.user)
            self.assertTrue(record.completed_at)
            self.assertEqual(task.status, status)
            self.assertEqual(task.remaining, left)
            self.balances(15 + left, 10 - left)
        with self.assertRaises(ValidationError):
            confirm(self.user, task.pk, uuid.uuid4(), 1)

    def test_wrong_route_and_thresholds(self):
        for destination, minimum in [(self.store, 0), (self.shelf, 12)]:
            with self.assertRaises(ValidationError):
                plan(self.user, self.source, destination, 1, "Restock", minimum, 12)

    def test_reservations_exclude_damage(self):
        self.task()
        with self.assertRaises(ValidationError):
            plan(self.user, self.source, self.shelf, 11, "Restock")
        self.balances(25, 0)

    def test_recheck_expiration(self):
        task = self.task()
        self.batch.expiration_date = timezone.localdate() - timedelta(days=1)
        self.batch.save()
        with self.assertRaises(ValidationError):
            confirm(self.user, task.pk, uuid.uuid4(), 1)
        self.balances(25, 0)

    def test_recheck_damage(self):
        task = self.task()
        self.source.damaged_quantity = 20
        self.source.save()
        with self.assertRaises(ValidationError):
            confirm(self.user, task.pk, uuid.uuid4(), 6)
        self.assertFalse(StockTransfer.objects.exists())

    def test_invalid_or_excess_amount(self):
        task = self.task()
        confirm(self.user, task.pk, uuid.uuid4(), 4)
        for value in [0, -1, 7]:
            with self.assertRaises(ValidationError):
                confirm(self.user, task.pk, uuid.uuid4(), value)
        self.balances(21, 4)

    def test_invalid_product_rule(self):
        task = self.task()
        other = Product.objects.create(category=self.batch.product.category, barcode="002",
            name="Tea", unit_of_measure="pieces", current_selling_price=10, minimum_stock_level=0)
        task.rule.product = other
        task.rule.save()
        with self.assertRaises(ValidationError):
            confirm(self.user, task.pk, uuid.uuid4(), 2)
        self.balances(25, 0)

    def test_access(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        task = self.task()
        other = Employee.objects.create_user(username="other", employee_number="W02", full_name="Other")
        with self.assertRaises(ValidationError):
            confirm(other, task.pk, uuid.uuid4(), 1)
        self.user.is_active = False
        self.user.save()
        with self.assertRaises(PermissionDenied):
            confirm(self.user, task.pk, uuid.uuid4(), 1)

    def test_web_flow_and_duplicate_post(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("dashboard")), self.url)
        response = self.client.post(self.url, dict(action="plan", source=self.source.pk,
            shelf=self.shelf.pk, planned=10, minimum=2, target=12, reason="Restock"), follow=True)
        self.assertContains(response, "Confirm transfer")
        task = ReplenishmentTask.objects.get()
        data = dict(action="confirm", number=str(uuid.uuid4()), task_id=task.pk, amount=4)
        for _ in range(2):
            self.assertContains(self.client.post(self.url, data, follow=True), "In Progress")
        self.assertEqual(StockTransfer.objects.count(), 1)
        self.balances(21, 4)

    def test_rollback_on_destination_overflow(self):
        task = self.task()
        StockBalance.objects.create(batch=self.batch, location=self.shelf, on_hand_quantity=999999999)
        with self.assertRaises(ValidationError):
            confirm(self.user, task.pk, uuid.uuid4(), 10)
        self.source.refresh_from_db()
        self.assertEqual(self.source.on_hand_quantity, 25)
        self.assertFalse(StockTransfer.objects.exists())
