# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-16 automatic task generation checks.

from datetime import timedelta
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from .agent import assess
from .models import (Category, Employee, Product, ProductBatch, ReplenishmentTask,
                     ShelfStockRule, StockBalance, StockLocation, StockTransfer)


class GenerationTests(TestCase):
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

    def test_fefo_split_metadata_and_repeat_preserve_stock(self):
        early = ProductBatch.objects.create(product=self.rule.product, batch_code="Early",
            expiration_date=timezone.localdate() + timedelta(days=1))
        first = StockBalance.objects.create(batch=early, location=self.store,
            on_hand_quantity=6, damaged_quantity=2)
        balances = StockBalance.objects.order_by("pk").values_list("pk", "on_hand_quantity", "damaged_quantity")
        before = list(balances)
        call_command("assess_shelves")
        tasks = list(ReplenishmentTask.objects.order_by("pk"))
        self.assertEqual([(t.source, t.planned) for t in tasks], [(first, 4), (self.source, 11)])
        for task in tasks:
            self.assertEqual(task.rule.shelf, self.shelf)
            self.assertEqual(task.source.batch.product, self.rule.product)
            self.assertEqual(task.creation_source, "AI Agent")
            self.assertIsNone(task.created_by)
            self.assertEqual(task.status, "Pending")
            self.assertTrue(task.created_at and task.priority and task.reason)
        assess()
        self.assertEqual(list(ReplenishmentTask.objects.order_by("pk")), tasks)
        self.assertEqual(list(balances.all()), before)
        self.assertFalse(StockTransfer.objects.exists())

    def test_shortage_clears_after_stock_arrives(self):
        self.rule.target = 25
        self.rule.save()
        assess()
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.shortage, 5)
        self.assertEqual(ReplenishmentTask.objects.get().planned, 20)
        with self.captureOnCommitCallbacks(execute=True):
            self.source.on_hand_quantity += 5
            self.source.save()
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.shortage, 0)
        self.assertEqual(list(ReplenishmentTask.objects.order_by("pk").values_list("planned", flat=True)), [20, 5])

    def test_no_saleable_source_records_entire_shortage(self):
        self.batch.expiration_date = timezone.localdate() - timedelta(days=1)
        self.batch.save()
        assess()
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.shortage, 15)
        self.assertFalse(ReplenishmentTask.objects.exists())

    def test_minimum_is_not_a_shortage(self):
        StockBalance.objects.create(batch=self.batch, location=self.shelf, on_hand_quantity=6, damaged_quantity=1)
        assess()
        self.assertFalse(ReplenishmentTask.objects.exists())
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.shortage, 0)

    def test_same_batch_two_storage_locations(self):
        other = StockLocation.objects.create(code="X", name="Annex", location_type="Storage")
        extra = StockBalance.objects.create(batch=self.batch, location=other, on_hand_quantity=4)
        self.rule.target = 26
        self.rule.save()
        assess()
        self.assertEqual({t.source: t.planned for t in ReplenishmentTask.objects.all()},
                         {self.source: 20, extra: 4})
        self.rule.refresh_from_db()
        self.assertEqual(self.rule.shortage, 2)
