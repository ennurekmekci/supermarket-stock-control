# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-16 planning and trigger checks.

from datetime import timedelta
from unittest.mock import patch
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from .agent import Policy, assess
from .models import (Category, Employee, Product, ProductBatch, ReplenishmentTask,
                     ShelfStockRule, StockBalance, StockLocation, StockTransfer)


class PlanningTests(TestCase):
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
        cls.rule = ShelfStockRule.objects.create(product=product, shelf=cls.shelf, minimum=5, target=15)

    def test_threshold_and_incoming(self):
        self.assertEqual(Policy.need(5, 5, 15, 0), 0)
        self.assertEqual(Policy.need(4, 5, 15, 3), 8)
        self.assertEqual(Policy.need(4, 5, 15, 12), 0)

    def test_partial_and_pending_reservations_across_shelves(self):
        task = ReplenishmentTask.objects.create(rule=self.rule, source=self.source,
            planned=10, created_by=self.user, assigned_to=self.user, status="In Progress")
        StockTransfer.objects.create(task=task, employee=self.user, amount=3)
        StockBalance.objects.create(batch=self.batch, location=self.shelf, on_hand_quantity=3)
        ReplenishmentTask.objects.create(rule=self.rule, source=self.source,
            planned=2, created_by=self.user)
        other = StockLocation.objects.create(code="C", name="Second", location_type="Shelf")
        ShelfStockRule.objects.create(product=self.rule.product, shelf=other, minimum=1, target=12)
        first, second = assess()
        self.assertEqual(first[2], [(self.source, 3)])
        self.assertEqual(second[2], [(self.source, 8)])
        self.assertEqual(second[3], 4)

    def test_fefo_excludes_expired_and_damage(self):
        for days in (-1, 1):
            batch = ProductBatch.objects.create(product=self.batch.product, batch_code=str(days),
                expiration_date=timezone.localdate() + timedelta(days=days))
            early = StockBalance.objects.create(batch=batch, location=self.store,
                on_hand_quantity=5, damaged_quantity=1)
        self.assertEqual(assess()[0][2], [(early, 4), (self.source, 11)])

    def test_schedule(self):
        with patch("inventory.management.commands.assess_shelves.assess") as run, patch(
                "inventory.management.commands.assess_shelves.sleep", side_effect=[None, StopIteration]) as wait:
            with self.assertRaises(StopIteration):
                call_command("assess_shelves", interval=60)
            self.assertEqual(run.call_count, 2)
            wait.assert_called_with(60)

    def test_after_stock_commit(self):
        with patch("inventory.agent.assess") as run:
            with self.captureOnCommitCallbacks(execute=True):
                self.source.damaged_quantity = 6
                self.source.save()
                run.assert_not_called()
            run.assert_called_once_with()
