# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-05 tests.

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Supplier


class SupplierManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = get_user_model().objects.create_user(
            username="supplier_staff",
            password="Test-Only-Strong-Pass-742!",
            employee_number="SUP-TEST-001",
            full_name="Supplier Test Employee",
        )
        category = Category.objects.create(
            code="SUP-CAT",
            name="Dairy",
            description="Dairy products.",
        )
        cls.product = Product.objects.create(
            barcode="SUP-PROD-001",
            name="Test Milk",
            category=category,
            unit_of_measure="pieces",
            current_selling_price=Decimal("45.50"),
            minimum_stock_level=Decimal("10"),
        )

    def setUp(self):
        self.client.force_login(self.employee)

    def supplier_data(self, **changes):
        data = {
            "code": "SUP-001",
            "business_name": "Demo Dairy Supplier",
            "contact_phone": "+90 555 000 00 00",
            "email": "supplier@example.com",
        }
        data.update(changes)
        return data

    def create_supplier(self, **changes):
        return Supplier.objects.create(
            **self.supplier_data(**changes)
        )

    def test_create_supplier_without_products_or_orders(self):
        response = self.client.post(
            reverse("supplier-create"),
            self.supplier_data(),
        )

        self.assertRedirects(response, reverse("supplier-list"))
        supplier = Supplier.objects.get(code="SUP-001")
        self.assertEqual(
            supplier.business_name, "Demo Dairy Supplier"
        )
        self.assertEqual(
            supplier.contact_phone, "+90 555 000 00 00"
        )
        self.assertEqual(supplier.email, "supplier@example.com")
        self.assertFalse(supplier.products.exists())

        listing = self.client.get(reverse("supplier-list"))
        self.assertContains(listing, "SUP-001")
        self.assertContains(listing, "No products assigned.")

    def test_update_supplier_and_assign_product(self):
        supplier = self.create_supplier()

        response = self.client.post(
            reverse("supplier-update", args=[supplier.pk]),
            self.supplier_data(
                code="SUP-UPDATED",
                business_name="Updated Supplier",
                contact_phone="+90 555 000 00 01",
                email="updated@example.com",
                products=[self.product.pk],
            ),
        )

        self.assertRedirects(response, reverse("supplier-list"))
        supplier.refresh_from_db()
        self.assertEqual(supplier.code, "SUP-UPDATED")
        self.assertEqual(supplier.business_name, "Updated Supplier")
        self.assertEqual(
            supplier.contact_phone, "+90 555 000 00 01"
        )
        self.assertEqual(supplier.email, "updated@example.com")
        self.assertEqual(
            list(supplier.products.all()), [self.product]
        )
        self.assertEqual(Supplier.objects.count(), 1)

        listing = self.client.get(reverse("supplier-list"))
        self.assertContains(listing, self.product.name)
        self.assertContains(listing, "+90 555 000 00 01")

    def test_duplicate_code_is_rejected_on_creation(self):
        self.create_supplier()

        response = self.client.post(
            reverse("supplier-create"),
            self.supplier_data(business_name="Duplicate"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("code", response.context["form"].errors)
        self.assertEqual(Supplier.objects.count(), 1)

    def test_duplicate_code_is_rejected_on_update(self):
        self.create_supplier()
        other = self.create_supplier(
            code="SUP-002",
            business_name="Other Supplier",
        )

        response = self.client.post(
            reverse("supplier-update", args=[other.pk]),
            self.supplier_data(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("code", response.context["form"].errors)
        other.refresh_from_db()
        self.assertEqual(other.code, "SUP-002")
        self.assertEqual(other.business_name, "Other Supplier")

    def test_invalid_email_is_rejected(self):
        response = self.client.post(
            reverse("supplier-create"),
            self.supplier_data(email="invalid"),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(Supplier.objects.count(), 0)

    def test_required_fields_are_validated(self):
        for field in (
            "code",
            "business_name",
            "contact_phone",
            "email",
        ):
            with self.subTest(field=field):
                response = self.client.post(
                    reverse("supplier-create"),
                    self.supplier_data(**{field: ""}),
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(Supplier.objects.count(), 0)

    def test_invalid_product_selection_is_rejected(self):
        response = self.client.post(
            reverse("supplier-create"),
            self.supplier_data(
                products=[self.product.pk + 999],
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("products", response.context["form"].errors)
        self.assertEqual(Supplier.objects.count(), 0)

    def test_anonymous_user_cannot_create_or_update_suppliers(self):
        supplier = self.create_supplier()
        self.client.logout()

        for url in (
            reverse("supplier-create"),
            reverse("supplier-update", args=[supplier.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.post(
                    url,
                    self.supplier_data(
                        business_name="Unauthorized change"
                    ),
                )

                self.assertRedirects(
                    response,
                    reverse("login") + "?next=" + url,
                )

        supplier.refresh_from_db()
        self.assertEqual(
            supplier.business_name, "Demo Dairy Supplier"
        )
        self.assertEqual(Supplier.objects.count(), 1)