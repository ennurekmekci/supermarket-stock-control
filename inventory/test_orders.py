# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-06 and US-07 tests.

from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from .models import (
    Category,
    Employee,
    Product,
    ProductBatch,
    PurchaseOrder,
    StockBalance,
)
from .order_services import (
    approve_order,
    cancel_order,
    create_order,
    send_order,
    update_order,
)
from .purchasing_models import Supplier


class PurchaseOrderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = Employee.objects.create_user(
            username="order_staff",
            password="TestPassword123!",
            employee_number="ORDER-001",
            full_name="Order Staff",
            role=Employee.Role.STAFF,
        )
        cls.manager = Employee.objects.create_user(
            username="order_manager",
            password="TestPassword123!",
            employee_number="ORDER-002",
            full_name="Order Manager",
            role=Employee.Role.MANAGER,
        )
        cls.inactive_manager = Employee.objects.create_user(
            username="inactive_order_manager",
            password="TestPassword123!",
            employee_number="ORDER-003",
            full_name="Inactive Manager",
            role=Employee.Role.MANAGER,
            is_active=False,
        )
        cls.category = Category.objects.create(
            code="ORDER-CAT",
            name="Dairy",
            description="Dairy products",
        )
        cls.product = Product.objects.create(
            barcode="ORDER-PRODUCT-001",
            name="Milk",
            category=cls.category,
            unit_of_measure="pieces",
            current_selling_price=Decimal("47.50"),
            minimum_stock_level=Decimal("10.000"),
            requires_expiration_tracking=True,
        )
        cls.other_product = Product.objects.create(
            barcode="ORDER-PRODUCT-002",
            name="Other product",
            category=cls.category,
            unit_of_measure="pieces",
            current_selling_price=Decimal("20.00"),
            minimum_stock_level=Decimal("0.000"),
        )
        cls.supplier = Supplier.objects.create(
            code="ORDER-SUP",
            business_name="Order Supplier",
            contact_phone="+90 555 000 00 00",
            email="orders@example.com",
        )
        cls.supplier.products.add(cls.product)

    def line_data(self, quantity="20.000", price="30.00", product=None):
        return [
            {
                "product": product if product is not None else self.product,
                "ordered_quantity": Decimal(quantity),
                "agreed_unit_price": Decimal(price),
            }
        ]

    def draft_order(self):
        return create_order(
            actor=self.staff,
            supplier=self.supplier,
            lines=self.line_data(),
        )

    def approved_order(self):
        order = self.draft_order()
        return approve_order(actor=self.manager, order_id=order.pk)

    def sent_order(self):
        order = self.approved_order()
        return send_order(actor=self.staff, order_id=order.pk)

    def test_employee_creates_draft_with_creator_and_line_details(self):
        order = self.draft_order()
        line = order.lines.get()

        self.assertTrue(order.order_number)
        self.assertIsNotNone(order.created_at)
        self.assertEqual(order.status, PurchaseOrder.Status.DRAFT)
        self.assertEqual(
            order.creation_source,
            PurchaseOrder.CreationSource.EMPLOYEE,
        )
        self.assertEqual(order.created_by, self.staff)
        self.assertEqual(order.supplier, self.supplier)
        self.assertIsNone(order.approved_by)
        self.assertIsNone(order.approved_at)
        self.assertIsNone(order.sent_at)
        self.assertEqual(line.line_number, 1)
        self.assertEqual(line.product, self.product)
        self.assertEqual(line.ordered_quantity, Decimal("20.000"))
        self.assertEqual(line.agreed_unit_price, Decimal("30.00"))

    def test_order_numbers_are_unique(self):
        first = self.draft_order()
        second = self.draft_order()

        self.assertNotEqual(first.order_number, second.order_number)

    def test_multiple_order_lines_are_numbered(self):
        self.supplier.products.add(self.other_product)
        lines = self.line_data()
        lines += self.line_data(
            quantity="5.000",
            price="12.50",
            product=self.other_product,
        )

        order = create_order(
            actor=self.staff,
            supplier=self.supplier,
            lines=lines,
        )

        self.assertEqual(
            list(order.lines.order_by("line_number").values_list(
                "line_number", flat=True
            )),
            [1, 2],
        )

    def test_empty_order_is_rejected_without_saving(self):
        with self.assertRaises(ValidationError):
            create_order(
                actor=self.staff,
                supplier=self.supplier,
                lines=[],
            )

        self.assertFalse(PurchaseOrder.objects.exists())

    def test_invalid_quantities_and_prices_are_rejected(self):
        cases = [
            ("0.000", "30.00"),
            ("-1.000", "30.00"),
            ("20.000", "-0.01"),
        ]

        for quantity, price in cases:
            with self.subTest(quantity=quantity, price=price):
                with self.assertRaises(ValidationError):
                    create_order(
                        actor=self.staff,
                        supplier=self.supplier,
                        lines=self.line_data(quantity, price),
                    )

                self.assertFalse(PurchaseOrder.objects.exists())

    def test_zero_purchase_price_is_allowed(self):
        order = create_order(
            actor=self.staff,
            supplier=self.supplier,
            lines=self.line_data(price="0.00"),
        )

        self.assertEqual(
            order.lines.get().agreed_unit_price,
            Decimal("0.00"),
        )

    def test_product_not_supplied_by_supplier_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_order(
                actor=self.staff,
                supplier=self.supplier,
                lines=self.line_data(product=self.other_product),
            )

        self.assertFalse(PurchaseOrder.objects.exists())

    def test_anonymous_and_inactive_employees_cannot_create_orders(self):
        for actor in (AnonymousUser(), self.inactive_manager):
            with self.subTest(actor=str(actor)):
                with self.assertRaises(PermissionDenied):
                    create_order(
                        actor=actor,
                        supplier=self.supplier,
                        lines=self.line_data(),
                    )

        self.assertFalse(PurchaseOrder.objects.exists())

    def test_staff_cannot_approve_even_with_superuser_permissions(self):
        order = self.draft_order()
        self.staff.is_staff = True
        self.staff.is_superuser = True
        self.staff.save(update_fields=["is_staff", "is_superuser"])

        with self.assertRaises(PermissionDenied):
            approve_order(actor=self.staff, order_id=order.pk)

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.DRAFT)
        self.assertIsNone(order.approved_by)
        self.assertIsNone(order.approved_at)

    def test_inactive_manager_cannot_approve(self):
        order = self.draft_order()

        with self.assertRaises(PermissionDenied):
            approve_order(actor=self.inactive_manager, order_id=order.pk)

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.DRAFT)

    def test_manager_approval_records_actor_and_time(self):
        order = self.approved_order()

        self.assertEqual(order.status, PurchaseOrder.Status.APPROVED)
        self.assertEqual(order.approved_by, self.manager)
        self.assertIsNotNone(order.approved_at)
        self.assertIsNone(order.sent_at)

    def test_approval_rechecks_supplier_product_relationship(self):
        order = self.draft_order()
        self.supplier.products.remove(self.product)

        with self.assertRaises(ValidationError):
            approve_order(actor=self.manager, order_id=order.pk)

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.DRAFT)
        self.assertIsNone(order.approved_by)

    def test_draft_cannot_be_sent_without_approval(self):
        order = self.draft_order()

        with self.assertRaises(ValidationError):
            send_order(actor=self.staff, order_id=order.pk)

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.DRAFT)
        self.assertIsNone(order.sent_at)

    def test_approved_status_without_approval_record_cannot_be_sent(self):
        order = self.draft_order()
        PurchaseOrder.objects.filter(pk=order.pk).update(
            status=PurchaseOrder.Status.APPROVED,
        )

        with self.assertRaises(ValidationError):
            send_order(actor=self.staff, order_id=order.pk)

        order.refresh_from_db()
        self.assertIsNone(order.sent_at)

    def test_editing_approved_order_requires_new_approval(self):
        order = self.approved_order()

        updated = update_order(
            actor=self.staff,
            order_id=order.pk,
            supplier=self.supplier,
            lines=self.line_data(quantity="25.000"),
        )

        self.assertEqual(updated.status, PurchaseOrder.Status.DRAFT)
        self.assertIsNone(updated.approved_by)
        self.assertIsNone(updated.approved_at)
        self.assertIsNone(updated.sent_at)
        self.assertEqual(
            updated.lines.get().ordered_quantity,
            Decimal("25.000"),
        )

        with self.assertRaises(ValidationError):
            send_order(actor=self.staff, order_id=updated.pk)

        approve_order(actor=self.manager, order_id=updated.pk)
        sent = send_order(actor=self.staff, order_id=updated.pk)

        self.assertEqual(sent.status, PurchaseOrder.Status.SENT)

    def test_invalid_edit_preserves_existing_order_and_approval(self):
        order = self.approved_order()
        original_approval_time = order.approved_at
        original_line_id = order.lines.get().pk

        with self.assertRaises(ValidationError):
            update_order(
                actor=self.staff,
                order_id=order.pk,
                supplier=self.supplier,
                lines=self.line_data(quantity="0.000"),
            )

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.APPROVED)
        self.assertEqual(order.approved_by, self.manager)
        self.assertEqual(order.approved_at, original_approval_time)
        self.assertEqual(order.lines.get().pk, original_line_id)
        self.assertEqual(
            order.lines.get().ordered_quantity,
            Decimal("20.000"),
        )

    def test_sending_records_time_without_creating_stock(self):
        order = self.sent_order()

        self.assertEqual(order.status, PurchaseOrder.Status.SENT)
        self.assertIsNotNone(order.sent_at)
        self.assertEqual(order.approved_by, self.manager)
        self.assertFalse(ProductBatch.objects.exists())
        self.assertFalse(StockBalance.objects.exists())

    def test_sent_order_cannot_be_edited_cancelled_or_sent_again(self):
        order = self.sent_order()
        original_sent_at = order.sent_at

        with self.assertRaises(ValidationError):
            update_order(
                actor=self.staff,
                order_id=order.pk,
                supplier=self.supplier,
                lines=self.line_data(quantity="99.000"),
            )

        with self.assertRaises(ValidationError):
            cancel_order(actor=self.staff, order_id=order.pk)

        with self.assertRaises(ValidationError):
            send_order(actor=self.staff, order_id=order.pk)

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.SENT)
        self.assertEqual(order.sent_at, original_sent_at)
        self.assertEqual(
            order.lines.get().ordered_quantity,
            Decimal("20.000"),
        )

    def test_draft_and_approved_orders_can_be_cancelled(self):
        for approved in (False, True):
            with self.subTest(approved=approved):
                order = (
                    self.approved_order()
                    if approved
                    else self.draft_order()
                )
                cancelled = cancel_order(
                    actor=self.staff,
                    order_id=order.pk,
                )

                self.assertEqual(
                    cancelled.status,
                    PurchaseOrder.Status.CANCELLED,
                )
                self.assertIsNone(cancelled.sent_at)

    def test_cancelled_order_cannot_be_approved_sent_or_edited(self):
        order = self.draft_order()
        cancel_order(actor=self.staff, order_id=order.pk)

        with self.assertRaises(ValidationError):
            approve_order(actor=self.manager, order_id=order.pk)

        with self.assertRaises(ValidationError):
            send_order(actor=self.staff, order_id=order.pk)

        with self.assertRaises(ValidationError):
            update_order(
                actor=self.staff,
                order_id=order.pk,
                supplier=self.supplier,
                lines=self.line_data(),
            )

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.CANCELLED)

    def test_deactivated_employee_cannot_change_existing_order(self):
        order = self.approved_order()
        Employee.objects.filter(pk=self.staff.pk).update(is_active=False)

        with self.assertRaises(PermissionDenied):
            send_order(actor=self.staff, order_id=order.pk)

        with self.assertRaises(PermissionDenied):
            cancel_order(actor=self.staff, order_id=order.pk)

        with self.assertRaises(PermissionDenied):
            update_order(
                actor=self.staff,
                order_id=order.pk,
                supplier=self.supplier,
                lines=self.line_data(),
            )

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.APPROVED)

    def test_order_pages_require_login(self):
        order = self.draft_order()
        urls = [
            "/orders/",
            "/orders/new/",
            f"/orders/{order.pk}/",
            f"/orders/{order.pk}/edit/",
        ]

        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login/", response.url)

    def test_staff_cannot_approve_by_direct_post(self):
        order = self.draft_order()
        self.client.force_login(self.staff)

        response = self.client.post(f"/orders/{order.pk}/approve/")

        self.assertEqual(response.status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.DRAFT)

    def test_order_actions_reject_get_requests(self):
        order = self.draft_order()
        self.client.force_login(self.manager)

        for action in ("approve", "send", "cancel"):
            with self.subTest(action=action):
                response = self.client.get(
                    f"/orders/{order.pk}/{action}/"
                )
                self.assertEqual(response.status_code, 405)

        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.DRAFT)
        