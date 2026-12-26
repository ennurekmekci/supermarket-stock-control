# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Employee access tests.

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


Employee = get_user_model()


class EmployeeAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.password = "Test-Only-Strong-Pass-742!"

        cls.staff = Employee.objects.create_user(
            username="test_staff",
            password=cls.password,
            employee_number="TEST-001",
            full_name="Test Staff",
            role=Employee.Role.STAFF,
        )

        cls.manager = Employee.objects.create_user(
            username="test_manager",
            password=cls.password,
            employee_number="TEST-002",
            full_name="Test Manager",
            role=Employee.Role.MANAGER,
        )

        cls.inactive = Employee.objects.create_user(
            username="test_inactive",
            password=cls.password,
            employee_number="TEST-003",
            full_name="Inactive Employee",
            is_active=False,
        )

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            reverse("login") + "?next=/",
        )

    def test_active_staff_and_manager_can_log_in(self):
        for employee in (self.staff, self.manager):
            with self.subTest(role=employee.role):
                self.client.logout()

                response = self.client.post(
                    reverse("login"),
                    {
                        "username": employee.username,
                        "password": self.password,
                    },
                )

                self.assertRedirects(response, reverse("dashboard"))

                dashboard = self.client.get(reverse("dashboard"))
                self.assertContains(dashboard, employee.full_name)
                self.assertContains(dashboard, employee.employee_number)
                self.assertContains(
                    dashboard,
                    employee.get_role_display(),
                )

    def test_wrong_password_does_not_create_session(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.staff.username,
                "password": "Incorrect-password",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_inactive_employee_cannot_log_in(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": self.inactive.username,
                "password": self.password,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_deactivated_employee_loses_dashboard_access(self):
        self.client.login(
            username=self.staff.username,
            password=self.password,
        )

        self.staff.is_active = False
        self.staff.save(update_fields=["is_active"])

        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            reverse("login") + "?next=/",
        )

    def test_logout_removes_dashboard_access(self):
        self.client.login(
            username=self.staff.username,
            password=self.password,
        )

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

        dashboard = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            dashboard,
            reverse("login") + "?next=/",
        )