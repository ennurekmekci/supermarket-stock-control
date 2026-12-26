# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-03 and US-04 tests.

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (
    Category,
    Product,
    ProductBatch,
    StockBalance,
    StockLocation,
)


class StockVisibilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = get_user_model().objects.create_user(
            username="stock_staff",
            password="Test-Only-Strong-Pass-742!",
            employee_number="STOCK-TEST-001",
            full_name="Stock Test Employee",
        )
        category = Category.objects.create(
            code="TEST-CAT",
            name="Test Category",
            description="Stock test products.",
        )
        cls.product = Product.objects.create(
            barcode="STOCK-001",
            name="Test Milk",
            category=category,
            unit_of_measure="pieces",
            current_selling_price=Decimal("45.50"),
            minimum_stock_level=Decimal("10"),
            requires_expiration_tracking=True,
        )
        cls.empty_product = Product.objects.create(
            barcode="STOCK-002",
            name="Empty Product",
            category=category,
            unit_of_measure="pieces",
            current_selling_price=Decimal("10"),
            minimum_stock_level=Decimal("0"),
        )
        cls.storage = StockLocation.objects.create(
            code="STORE-01",
            name="Storage",
            location_type=StockLocation.LocationType.STORAGE,
        )
        cls.shelf = StockLocation.objects.create(
            code="SHELF-01",
            name="Shelf",
            location_type=StockLocation.LocationType.SHELF,
        )

    def setUp(self):
        self.client.force_login(self.employee)
        self.today = timezone.localdate()

        self.today_batch = ProductBatch.objects.create(
            product=self.product,
            batch_code="TODAY",
            expiration_date=self.today,
        )
        self.expired_batch = ProductBatch.objects.create(
            product=self.product,
            batch_code="EXPIRED",
            expiration_date=self.today - timedelta(days=1),
        )
        self.future_batch = ProductBatch.objects.create(
            product=self.product,
            batch_code="FUTURE",
            expiration_date=self.today + timedelta(days=5),
        )
        self.undated_batch = ProductBatch.objects.create(
            product=self.empty_product,
            batch_code="UNDATED",
        )

        self.balance = StockBalance.objects.create(
            batch=self.today_batch,
            location=self.storage,
            on_hand_quantity=Decimal("20"),
            damaged_quantity=Decimal("2"),
        )
        StockBalance.objects.create(
            batch=self.today_batch,
            location=self.shelf,
            on_hand_quantity=Decimal("5"),
            damaged_quantity=Decimal("1"),
        )
        self.expired_balance = StockBalance.objects.create(
            batch=self.expired_batch,
            location=self.storage,
            on_hand_quantity=Decimal("7"),
            damaged_quantity=Decimal("1"),
        )
        StockBalance.objects.create(
            batch=self.future_batch,
            location=self.storage,
            on_hand_quantity=Decimal("9"),
        )

    def test_expiration_boundary_and_undated_batch(self):
        self.assertFalse(self.today_batch.is_expired)
        self.assertTrue(self.expired_batch.is_expired)
        self.assertFalse(self.future_batch.is_expired)
        self.assertFalse(self.undated_batch.is_expired)

    def test_saleable_quantity_excludes_damage_and_expired_stock(self):
        self.assertEqual(
            self.balance.saleable_quantity, Decimal("18")
        )
        self.assertEqual(
            self.expired_balance.saleable_quantity, Decimal("0")
        )

        self.expired_balance.refresh_from_db()
        self.assertEqual(
            self.expired_balance.on_hand_quantity, Decimal("7")
        )

        undated_balance = StockBalance.objects.create(
            batch=self.undated_batch,
            location=self.storage,
            on_hand_quantity=Decimal("3"),
            damaged_quantity=Decimal("1"),
        )
        self.assertEqual(
            undated_balance.saleable_quantity, Decimal("2")
        )

    def test_stock_page_displays_balances_and_correct_totals(self):
        response = self.client.get(reverse("stock-overview"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["balances"]), 4)

        totals = {
            row["product"].pk: row
            for row in response.context["product_totals"]
        }
        total = totals[self.product.pk]

        self.assertEqual(total["on_hand"], Decimal("41"))
        self.assertEqual(total["damaged"], Decimal("4"))
        self.assertEqual(total["saleable"], Decimal("31"))

        empty = totals[self.empty_product.pk]
        self.assertEqual(empty["on_hand"], Decimal("0"))
        self.assertEqual(empty["saleable"], Decimal("0"))

        self.assertContains(response, "STOCK-001")
        self.assertContains(response, "STORE-01")
        self.assertContains(response, "SHELF-01")

    def test_expiration_page_orders_dates_and_identifies_undated(self):
        response = self.client.get(
            reverse("batch-expiration-list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["batches"]),
            [
                self.expired_batch,
                self.today_batch,
                self.future_batch,
                self.undated_batch,
            ],
        )
        self.assertContains(response, "No expiration date")
        self.assertContains(response, "Undated")
        self.assertContains(response, "Not expired")
        self.assertContains(response, "Expired")

    def test_tracking_product_requires_expiration_date(self):
        batch = ProductBatch(
            product=self.product,
            batch_code="MISSING-DATE",
        )

        with self.assertRaises(ValidationError) as error:
            batch.full_clean()

        self.assertIn(
            "expiration_date",
            error.exception.message_dict,
        )

        self.undated_batch.full_clean()

    def test_duplicate_batch_location_is_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StockBalance.objects.create(
                    batch=self.today_batch,
                    location=self.storage,
                    on_hand_quantity=Decimal("1"),
                )

    def test_invalid_stock_quantities_are_rejected(self):
        for on_hand, damaged in (
            ("-1", "0"),
            ("1", "-1"),
            ("1", "2"),
        ):
            with self.subTest(on_hand=on_hand, damaged=damaged):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        StockBalance.objects.create(
                            batch=self.undated_batch,
                            location=self.shelf,
                            on_hand_quantity=Decimal(on_hand),
                            damaged_quantity=Decimal(damaged),
                        )

    def test_stock_pages_require_login(self):
        self.client.logout()

        for name in ("stock-overview", "batch-expiration-list"):
            with self.subTest(page=name):
                url = reverse(name)
                response = self.client.get(url)

                self.assertRedirects(
                    response,
                    reverse("login") + "?next=" + url,
                )