# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-01 tests.

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category


class CategoryManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = get_user_model().objects.create_user(
            username="category_staff",
            password="Test-Only-Strong-Pass-742!",
            employee_number="CAT-TEST-001",
            full_name="Category Test Employee",
        )

    def setUp(self):
        self.client.force_login(self.employee)

    def test_create_category_without_products(self):
        response = self.client.post(
            reverse("category-create"),
            {
                "code": "CAT-001",
                "name": "Dairy",
                "description": "Milk and dairy products.",
            },
        )

        self.assertRedirects(response, reverse("category-list"))
        category = Category.objects.get(code="CAT-001")
        self.assertEqual(category.name, "Dairy")
        self.assertEqual(
            category.description,
            "Milk and dairy products.",
        )

        listing = self.client.get(reverse("category-list"))
        self.assertContains(listing, "CAT-001")
        self.assertContains(listing, "Dairy")

    def test_update_category(self):
        category = Category.objects.create(
            code="CAT-001",
            name="Dairy",
            description="Original description.",
        )

        response = self.client.post(
            reverse("category-update", args=[category.pk]),
            {
                "code": "CAT-002",
                "name": "Dairy Products",
                "description": "Updated description.",
            },
        )

        self.assertRedirects(response, reverse("category-list"))
        category.refresh_from_db()
        self.assertEqual(category.code, "CAT-002")
        self.assertEqual(category.name, "Dairy Products")
        self.assertEqual(category.description, "Updated description.")
        self.assertEqual(Category.objects.count(), 1)

    def test_duplicate_code_is_rejected_on_creation(self):
        Category.objects.create(
            code="CAT-001",
            name="Dairy",
            description="Original description.",
        )

        response = self.client.post(
            reverse("category-create"),
            {
                "code": "CAT-001",
                "name": "Duplicate",
                "description": "Duplicate description.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("code", response.context["form"].errors)
        self.assertEqual(Category.objects.count(), 1)

    def test_duplicate_code_is_rejected_on_update(self):
        Category.objects.create(
            code="CAT-001",
            name="Dairy",
            description="Dairy products.",
        )
        category = Category.objects.create(
            code="CAT-002",
            name="Bakery",
            description="Bread products.",
        )

        response = self.client.post(
            reverse("category-update", args=[category.pk]),
            {
                "code": "CAT-001",
                "name": "Changed name",
                "description": "Changed description.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("code", response.context["form"].errors)
        category.refresh_from_db()
        self.assertEqual(category.code, "CAT-002")
        self.assertEqual(category.name, "Bakery")
        self.assertEqual(category.description, "Bread products.")

    def test_required_fields_are_validated(self):
        response = self.client.post(
            reverse("category-create"),
            {"code": "", "name": "", "description": ""},
        )

        self.assertEqual(response.status_code, 200)
        for field in ("code", "name", "description"):
            self.assertIn(field, response.context["form"].errors)
        self.assertEqual(Category.objects.count(), 0)

    def test_anonymous_user_cannot_create_or_update_categories(self):
        category = Category.objects.create(
            code="CAT-001",
            name="Dairy",
            description="Original description.",
        )
        self.client.logout()

        for url in (
            reverse("category-create"),
            reverse("category-update", args=[category.pk]),
        ):
            with self.subTest(url=url):
                response = self.client.post(
                    url,
                    {
                        "code": "CAT-999",
                        "name": "Unauthorized change",
                        "description": "Must not be saved.",
                    },
                )
                self.assertRedirects(
                    response,
                    reverse("login") + "?next=" + url,
                )

        category.refresh_from_db()
        self.assertEqual(category.code, "CAT-001")
        self.assertEqual(Category.objects.count(), 1)
        