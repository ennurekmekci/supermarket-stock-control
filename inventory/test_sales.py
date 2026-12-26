# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-10 tests.

import uuid
from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (Category, Employee, Product, ProductBatch, Sale,
                     StockBalance, StockLocation, SaleLine)
from .sale_services import record_sale


class SaleTests(TestCase):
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
                                                on_hand_quantity=10, damaged_quantity=2)
        cls.key = cls.stock.pk
        cls.url = reverse("sales")

    def unchanged(self):
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.on_hand_quantity, 10)
        self.assertFalse(Sale.objects.exists())
        self.assertFalse(SaleLine.objects.exists())

    def reject(self, lines):
        with self.assertRaises(ValidationError):
            record_sale(self.user, uuid.uuid4(), lines)
        self.unchanged()

    def test_sale_details_and_price_history(self):
        number = uuid.uuid4()
        sale = record_sale(self.user, number, [(self.key, "1.250"), (self.key, 2)])
        Product.objects.update(current_selling_price=50)
        sale.refresh_from_db()
        self.assertEqual(sale.number, number)
        self.assertEqual(sale.employee, self.user)
        self.assertTrue(sale.completed_at)
        self.assertEqual(sale.total_amount, 130)
        first, second = sale.lines.all()
        self.assertEqual((first.line_number, second.line_number), (1, 2))
        self.assertEqual((first.batch, first.shelf), (self.batch, self.shelf))
        self.assertEqual(first.actual_unit_selling_price, 40)
        self.assertEqual(first.line_total, 50)
        self.assertEqual(record_sale(self.user, uuid.uuid4(), [(self.key, 1)]).total_amount, 50)

    def test_combined_limit(self):
        self.reject([(self.key, 5), (self.key, 4)])

    def test_exact_saleable_limit_preserves_damage(self):
        record_sale(self.user, uuid.uuid4(), [(self.key, 8)])
        self.stock.refresh_from_db()
        self.assertEqual((self.stock.on_hand_quantity, self.stock.damaged_quantity), (2, 2))

    def test_invalid_quantity_and_empty_sale(self):
        self.reject([])
        for value in [0, -1, "0.0001", "NaN", "x"]:
            self.reject([(self.key, value)])

    def test_storage_or_missing_source_rejected(self):
        source = StockBalance.objects.create(batch=self.batch, location=self.store, on_hand_quantity=5)
        self.reject([(source.pk, 1)])
        self.reject([(999999, 1)])

    def test_expired_batch(self):
        ProductBatch.objects.update(expiration_date=timezone.localdate() - timedelta(days=1))
        self.reject([(self.key, 1)])

    def test_expiry_today(self):
        ProductBatch.objects.update(expiration_date=timezone.localdate())
        record_sale(self.user, uuid.uuid4(), [(self.key, 1)])
        self.assertEqual(SaleLine.objects.count(), 1)

    def test_multiple_batches_and_atomic_rejection(self):
        batch = ProductBatch.objects.create(product=self.batch.product, batch_code="C",
                                            expiration_date=timezone.localdate())
        other = StockBalance.objects.create(batch=batch, location=self.shelf, on_hand_quantity=3)
        self.reject([(self.key, 1), (other.pk, 4)])
        other.refresh_from_db()
        self.assertEqual(other.on_hand_quantity, 3)
        sale = record_sale(self.user, uuid.uuid4(), [(self.key, 1), (other.pk, 2)])
        self.assertEqual(sale.total_amount, 120)
        other.refresh_from_db()
        self.stock.refresh_from_db()
        self.assertEqual((self.stock.on_hand_quantity, other.on_hand_quantity), (9, 1))

    def test_access(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        Employee.objects.update(is_active=False)
        with self.assertRaises(PermissionDenied):
            record_sale(self.user, uuid.uuid4(), [(self.key, 1)])
        self.unchanged()

    def test_web_duplicate_confirmation(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        data = {"number": str(response.context["form"]["number"].value()),
                "source": [self.key, self.key], "quantity": ["2", "1"]}
        self.assertContains(self.client.post(self.url, data, follow=True), "Sale total 120")
        self.assertContains(self.client.post(self.url, data), "already been recorded")
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.on_hand_quantity, 7)
        self.assertEqual(Sale.objects.count(), 1)
        self.assertEqual(SaleLine.objects.count(), 2)

    def test_invalid_second_line(self):
        self.client.force_login(self.user)
        response = self.client.post(self.url, {"number": uuid.uuid4(), "source": [self.key, ""],
                                               "quantity": ["1", "2"]})
        self.assertContains(response, "Line 2")
        self.unchanged()
