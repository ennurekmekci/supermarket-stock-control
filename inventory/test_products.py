# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-02 tests.

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product


class ProductManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = get_user_model().objects.create_user(
            username="product_staff",
            password="Test-Only-Strong-Pass-742!",
            employee_number="PROD-TEST-001",
            full_name="Product Test Employee",
        )
        cls.category = Category.objects.create(
            code="CAT-001",
            name="Dairy",
            description="Milk and dairy products.",
        )

    def setUp(self):
        self.client.force_login(self.employee)

    def product_data(self, **changes):
        data = {
            "barcode": "8690000000001",
            "name": "Milk 1L",
            "category": self.category.pk,
            "unit_of_measure": "pieces",
            "current_selling_price": "45.50",
            "minimum_stock_level": "10.000",
            "requires_expiration_tracking": "on",
        }
        data.update(changes)
        return data

    def create_product(self, **changes):
        data = self.product_data(**changes)
        data["category"] = self.category
        data["requires_expiration_tracking"] = True
        return Product.objects.create(**data)

    def test_register_product_before_receiving_stock(self):
        response = self.client.post(
            reverse("product-create"),
            self.product_data(),
        )

        self.assertRedirects(response, reverse("product-list"))

        product = Product.objects.get(barcode="8690000000001")
        self.assertEqual(product.name, "Milk 1L")
        self.assertEqual(product.category, self.category)
        self.assertEqual(product.unit_of_measure, "pieces")
        self.assertEqual(
            product.current_selling_price, Decimal("45.50")
        )
        self.assertEqual(product.minimum_stock_level, Decimal("10"))
        self.assertTrue(product.requires_expiration_tracking)

        listing = self.client.get(reverse("product-list"))
        self.assertContains(listing, product.barcode)
        self.assertContains(listing, product.name)
        self.assertContains(listing, self.category.name)

    def test_update_product_fields(self):
        product = self.create_product()
        other_category = Category.objects.create(
            code="CAT-002",
            name="Other",
            description="Other products.",
        )
        data = self.product_data(
            barcode="8690000000002",
            name="Updated Product",
            category=other_category.pk,
            unit_of_measure="kilograms",
            current_selling_price="47.50",
            minimum_stock_level="2.500",
        )
        data.pop("requires_expiration_tracking")

        response = self.client.post(
            reverse("product-update", args=[product.pk]),
            data,
        )

        self.assertRedirects(response, reverse("product-list"))
        product.refresh_from_db()
        self.assertEqual(product.barcode, "8690000000002")
        self.assertEqual(product.name, "Updated Product")
        self.assertEqual(product.category, other_category)
        self.assertEqual(product.unit_of_measure, "kilograms")
        self.assertEqual(
            product.current_selling_price, Decimal("47.50")
        )
        self.assertEqual(
            product.minimum_stock_level, Decimal("2.500")
        )
        self.assertFalse(product.requires_expiration_tracking)
        self.assertEqual(Product.objects.count(), 1)

    def test_duplicate_barcode_is_rejected_on_creation(self):
        self.create_product()

        response = self.client.post(
            reverse("product-create"),
            self.product_data(name="Duplicate"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("barcode", response.context["form"].errors)
        self.assertEqual(Product.objects.count(), 1)

    def test_duplicate_barcode_is_rejected_on_update(self):
        self.create_product()
        other = self.create_product(
            barcode="8690000000002",
            name="Other Product",
        )

        response = self.client.post(
            reverse("product-update", args=[other.pk]),
            self.product_data(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("barcode", response.context["form"].errors)
        other.refresh_from_db()
        self.assertEqual(other.barcode, "8690000000002")
        self.assertEqual(other.name, "Other Product")

    def test_negative_values_are_rejected(self):
        for field in ("current_selling_price", "minimum_stock_level"):
            with self.subTest(field=field):
                response = self.client.post(
                    reverse("product-create"),
                    self.product_data(**{field: "-1"}),
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(Product.objects.count(), 0)

    def test_zero_price_and_stock_threshold_are_allowed(self):
        response = self.client.post(
            reverse("product-create"),
            self.product_data(
                current_selling_price="0",
                minimum_stock_level="0",
            ),
        )

        self.assertRedirects(response, reverse("product-list"))
        product = Product.objects.get()
        self.assertEqual(product.current_selling_price, Decimal("0"))
        self.assertEqual(product.minimum_stock_level, Decimal("0"))

    def test_category_must_exist_and_is_required(self):
        missing_pk = self.category.pk + 999

        for value in ("", missing_pk):
            with self.subTest(category=value):
                response = self.client.post(
                    reverse("product-create"),
                    self.product_data(category=value),
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    "category", response.context["form"].errors
                )
                self.assertEqual(Product.objects.count(), 0)

    def test_required_product_fields_are_validated(self):
        fields = (
            "barcode",
            "name",
            "unit_of_measure",
            "current_selling_price",
            "minimum_stock_level",
        )

        for field in fields:
            with self.subTest(field=field):
                response = self.client.post(
                    reverse("product-create"),
                    self.product_data(**{field: ""}),
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(Product.objects.count(), 0)

    def test_anonymous_user_cannot_create_or_update_products(self):
        product = self.create_product()
        self.client.logout()

        for url in (
            reverse("product-create"),
            reverse("product-update", args=[product.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.post(
                    url,
                    self.product_data(name="Unauthorized change"),
                )

                self.assertRedirects(
                    response,
                    reverse("login") + "?next=" + url,
                )

        product.refresh_from_db()
        self.assertEqual(product.name, "Milk 1L")
        self.assertEqual(Product.objects.count(), 1)