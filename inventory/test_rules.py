# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-15 shelf stock rule tests.

from datetime import timedelta
from django.utils import timezone
from .models import Category, Employee, Product, ProductBatch, StockLocation
from django.test import TestCase
from django.urls import reverse

from .models import ShelfStockRule, StockBalance


class ShelfRuleTests(TestCase):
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
        cls.url = reverse("rules")

    def setUp(self):
        self.client.force_login(self.user)
        self.data = dict(product=self.batch.product_id, shelf=self.shelf.pk, minimum=0, target=10)

    def balances(self):
        return list(StockBalance.objects.order_by("pk").values_list(
            "batch_id", "location_id", "on_hand_quantity", "damaged_quantity"))

    def test_create_and_edit_preserve_stock(self):
        StockBalance.objects.create(batch=self.batch, location=self.shelf,
                                    on_hand_quantity=4, damaged_quantity=1)
        before = self.balances()
        self.assertRedirects(self.client.post(self.url, self.data), self.url)
        rule = ShelfStockRule.objects.get()
        self.assertEqual((rule.minimum, rule.target), (0, 10))
        self.assertEqual(self.balances(), before)
        response = self.client.post(reverse("edit-rule", args=[rule.pk]), dict(
            self.data, minimum=5, target=12, shelf=self.store.pk))
        self.assertRedirects(response, self.url)
        rule.refresh_from_db()
        self.assertEqual((rule.shelf_id, rule.product_id, rule.minimum, rule.target),
                         (self.shelf.pk, self.batch.product_id, 5, 12))
        self.assertEqual(self.balances(), before)

    def test_duplicate_pair_is_rejected(self):
        self.client.post(self.url, self.data)
        result = self.client.post(self.url, dict(self.data, target=20))
        self.assertTrue(result.context["form"].errors)
        self.assertEqual(ShelfStockRule.objects.get().target, 10)

    def test_invalid_thresholds(self):
        for minimum, target in [(-1, 10), (5, 5), (6, 5)]:
            with self.subTest(minimum=minimum, target=target):
                result = self.client.post(self.url, dict(self.data, minimum=minimum, target=target))
                self.assertTrue(result.context["form"].errors)
                self.assertFalse(ShelfStockRule.objects.exists())

    def test_requires_product_and_shelf(self):
        for changes in [dict(product=""), dict(shelf=""), dict(shelf=self.store.pk)]:
            with self.subTest(changes=changes):
                result = self.client.post(self.url, dict(self.data, **changes))
                self.assertTrue(result.context["form"].errors)
                self.assertFalse(ShelfStockRule.objects.exists())
