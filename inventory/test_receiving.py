# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-08 tests.

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.utils import timezone

from .models import (
    Category,
    Employee,
    GoodsReceipt,
    Product,
    ProductBatch,
    PurchaseOrder,
    StockBalance,
    StockLocation,
)
from .order_services import approve_order, create_order, send_order
from .purchasing_models import Supplier
from .receiving_services import (
    confirm_receipt,
    create_receipt,
    outstanding_quantity,
    received_quantity,
)


class GoodsReceivingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.employee = Employee.objects.create_user(
            username="receiver",
            employee_number="REC-001",
            full_name="Receiving Employee",
            role=Employee.Role.STAFF,
        )
        cls.manager = Employee.objects.create_user(
            username="receiving_manager",
            employee_number="REC-002",
            full_name="Receiving Manager",
            role=Employee.Role.MANAGER,
        )
        category = Category.objects.create(
            code="REC-CAT",
            name="Dairy",
            description="Dairy products",
        )
        cls.product = Product.objects.create(
            barcode="REC-PRODUCT",
            name="Milk",
            category=category,
            unit_of_measure="pieces",
            current_selling_price=Decimal("47.50"),
            minimum_stock_level=Decimal("10.000"),
            requires_expiration_tracking=True,
        )
        cls.supplier = Supplier.objects.create(
            code="REC-SUP",
            business_name="Receiving Supplier",
            contact_phone="05550000000",
            email="receiving@example.com",
        )
        cls.supplier.products.add(cls.product)
        cls.location = StockLocation.objects.create(
            code="REC-STORAGE",
            name="Receiving Storage",
            location_type="Storage",
        )

    def make_order(self, sent=True):
        order = create_order(
            actor=self.employee,
            supplier=self.supplier,
            lines=[
                {
                    "product": self.product,
                    "ordered_quantity": Decimal("25.000"),
                    "agreed_unit_price": Decimal("30.00"),
                }
            ],
        )
        if sent:
            approve_order(actor=self.manager, order_id=order.pk)
            order = send_order(actor=self.employee, order_id=order.pk)
        return order

    def line_data(self, order, quantity="10.000", **changes):
        data = {
            "order_line": order.lines.get(),
            "batch_code": "REC-BATCH",
            "expiration_date": timezone.localdate() + timedelta(days=30),
            "location": self.location,
            "accepted_quantity": Decimal(quantity),
            "actual_unit_price": Decimal("31.50"),
            "is_damaged": False,
        }
        data.update(changes)
        return data

    def make_receipt(self, order, quantity="10.000", **changes):
        return create_receipt(
            actor=self.employee,
            order_id=order.pk,
            lines=[self.line_data(order, quantity, **changes)],
        )

    def confirm(self, receipt):
        return confirm_receipt(
            actor=self.employee,
            receipt_id=receipt.pk,
        )

    def test_saved_receipt_records_details_without_adding_stock(self):
        order = self.make_order()
        receipt = self.make_receipt(order)
        line = receipt.lines.get()

        self.assertTrue(receipt.receipt_number)
        self.assertEqual(receipt.order, order)
        self.assertEqual(receipt.received_by, self.employee)
        self.assertIsNotNone(receipt.created_at)
        self.assertIsNone(receipt.confirmed_at)
        self.assertEqual(line.order_line, order.lines.get())
        self.assertEqual(line.batch.product, self.product)
        self.assertEqual(line.location, self.location)
        self.assertEqual(line.accepted_quantity, Decimal("10.000"))
        self.assertEqual(line.actual_unit_price, Decimal("31.50"))
        self.assertFalse(StockBalance.objects.exists())
        self.assertEqual(received_quantity(order.lines.get()), Decimal("0"))

    def test_partial_then_complete_receipts_update_stock_and_status(self):
        order = self.make_order()
        self.confirm(self.make_receipt(order, "10.000"))

        order.refresh_from_db()
        self.assertEqual(
            order.status, PurchaseOrder.Status.PARTIALLY_RECEIVED
        )
        self.assertEqual(received_quantity(order.lines.get()), Decimal("10"))
        self.assertEqual(outstanding_quantity(order.lines.get()), Decimal("15"))
        self.assertEqual(
            StockBalance.objects.get().on_hand_quantity, Decimal("10")
        )

        self.confirm(self.make_receipt(order, "15.000"))

        order.refresh_from_db()
        balance = StockBalance.objects.get()
        self.assertEqual(order.status, PurchaseOrder.Status.COMPLETED)
        self.assertEqual(outstanding_quantity(order.lines.get()), Decimal("0"))
        self.assertEqual(balance.on_hand_quantity, Decimal("25"))
        self.assertEqual(balance.damaged_quantity, Decimal("0"))
        self.assertEqual(balance.saleable_quantity, Decimal("25"))
        self.assertEqual(ProductBatch.objects.count(), 1)

    def test_confirming_same_receipt_twice_does_not_add_stock_again(self):
        order = self.make_order()
        receipt = self.make_receipt(order)
        self.confirm(receipt)

        with self.assertRaises(ValidationError):
            self.confirm(receipt)

        self.assertEqual(
            StockBalance.objects.get().on_hand_quantity, Decimal("10")
        )
        self.assertEqual(received_quantity(order.lines.get()), Decimal("10"))

    def test_only_sent_or_partially_received_orders_allow_receipts(self):
        order = self.make_order(sent=False)

        for status in PurchaseOrder.Status.values:
            if status in (
                PurchaseOrder.Status.SENT,
                PurchaseOrder.Status.PARTIALLY_RECEIVED,
            ):
                continue

            with self.subTest(status=status):
                PurchaseOrder.objects.filter(pk=order.pk).update(status=status)
                with self.assertRaises(ValidationError):
                    self.make_receipt(order)

        self.assertFalse(GoodsReceipt.objects.exists())
        self.assertFalse(StockBalance.objects.exists())

    def test_quantity_cannot_exceed_outstanding(self):
        order = self.make_order()

        with self.assertRaises(ValidationError):
            self.make_receipt(order, "26.000")

        self.confirm(self.make_receipt(order, "10.000"))

        with self.assertRaises(ValidationError):
            self.make_receipt(order, "16.000")

        self.assertEqual(
            StockBalance.objects.get().on_hand_quantity, Decimal("10")
        )

    def test_multiple_lines_cannot_collectively_exceed_ordered_quantity(self):
        order = self.make_order()

        with self.assertRaises(ValidationError):
            create_receipt(
                actor=self.employee,
                order_id=order.pk,
                lines=[
                    self.line_data(order, "15.000"),
                    self.line_data(order, "15.000"),
                ],
            )

        self.assertFalse(GoodsReceipt.objects.exists())
        self.assertFalse(ProductBatch.objects.exists())

    def test_confirmation_rechecks_remaining_quantity(self):
        order = self.make_order()
        first = self.make_receipt(order, "20.000")
        second = self.make_receipt(order, "10.000")
        self.confirm(first)

        with self.assertRaises(ValidationError):
            self.confirm(second)

        second.refresh_from_db()
        self.assertIsNone(second.confirmed_at)
        self.assertEqual(
            StockBalance.objects.get().on_hand_quantity, Decimal("20")
        )

    def test_damaged_units_are_rejected(self):
        order = self.make_order()

        with self.assertRaises(ValidationError):
            self.make_receipt(order, is_damaged=True)

        self.assertFalse(GoodsReceipt.objects.exists())
        self.assertFalse(StockBalance.objects.exists())

    def test_expired_batch_and_missing_required_date_are_rejected(self):
        order = self.make_order()

        for date in (None, timezone.localdate() - timedelta(days=1)):
            with self.subTest(expiration_date=date):
                with self.assertRaises(ValidationError):
                    self.make_receipt(order, expiration_date=date)

        self.assertFalse(GoodsReceipt.objects.exists())
        self.assertFalse(ProductBatch.objects.exists())

    def test_batch_expiring_today_can_be_received(self):
        order = self.make_order()
        receipt = self.make_receipt(
            order, expiration_date=timezone.localdate()
        )
        self.confirm(receipt)

        self.assertEqual(
            StockBalance.objects.get().saleable_quantity, Decimal("10")
        )

    def test_confirmation_rechecks_batch_expiration(self):
        order = self.make_order()
        receipt = self.make_receipt(order)
        ProductBatch.objects.filter(pk=receipt.lines.get().batch_id).update(
            expiration_date=timezone.localdate() - timedelta(days=1)
        )

        with self.assertRaises(ValidationError):
            self.confirm(receipt)

        receipt.refresh_from_db()
        self.assertIsNone(receipt.confirmed_at)
        self.assertFalse(StockBalance.objects.exists())

    def test_invalid_quantity_or_price_rolls_back_receipt(self):
        order = self.make_order()
        cases = [
            {"accepted_quantity": Decimal("0")},
            {"accepted_quantity": Decimal("-1")},
            {"actual_unit_price": Decimal("-0.01")},
        ]

        for changes in cases:
            with self.subTest(changes=changes):
                with self.assertRaises(ValidationError):
                    self.make_receipt(order, **changes)

        self.assertFalse(GoodsReceipt.objects.exists())
        self.assertFalse(ProductBatch.objects.exists())

    def test_order_line_from_another_order_is_rejected(self):
        order = self.make_order()
        other_order = self.make_order()

        with self.assertRaises(ValidationError):
            self.make_receipt(
                order, order_line=other_order.lines.get()
            )

        self.assertFalse(GoodsReceipt.objects.exists())

    def test_existing_batch_expiration_cannot_be_changed_by_receipt(self):
        order = self.make_order()
        self.confirm(self.make_receipt(order))

        with self.assertRaises(ValidationError):
            self.make_receipt(
                order,
                expiration_date=timezone.localdate() + timedelta(days=60),
            )

        self.assertEqual(
            StockBalance.objects.get().on_hand_quantity, Decimal("10")
        )

    def test_empty_receipt_is_rejected(self):
        order = self.make_order()

        with self.assertRaises(ValidationError):
            create_receipt(
                actor=self.employee,
                order_id=order.pk,
                lines=[],
            )

        self.assertFalse(GoodsReceipt.objects.exists())

    def test_anonymous_and_inactive_employees_cannot_receive(self):
        order = self.make_order()
        receipt = self.make_receipt(order)
        Employee.objects.filter(pk=self.employee.pk).update(is_active=False)

        for actor in (AnonymousUser(), self.employee):
            with self.subTest(actor=str(actor)):
                with self.assertRaises(PermissionDenied):
                    create_receipt(
                        actor=actor,
                        order_id=order.pk,
                        lines=[self.line_data(order)],
                    )
                with self.assertRaises(PermissionDenied):
                    confirm_receipt(actor=actor, receipt_id=receipt.pk)

        self.assertFalse(StockBalance.objects.exists())

    def test_delivery_to_shelf_is_rejected(self):
        order = self.make_order()
        shelf = StockLocation.objects.create(
            code="REC-SHELF",
            name="Receiving Shelf",
            location_type="Shelf",
        )

        with self.assertRaises(ValidationError):
            self.make_receipt(order, location=shelf)

        self.assertFalse(GoodsReceipt.objects.exists())
        self.assertFalse(StockBalance.objects.exists())

    def test_confirmation_rechecks_storage_location(self):
        order = self.make_order()
        receipt = self.make_receipt(order)
        StockLocation.objects.filter(pk=self.location.pk).update(
            location_type="Shelf",
        )

        with self.assertRaises(ValidationError):
            self.confirm(receipt)

        receipt.refresh_from_db()
        self.assertFalse(receipt.is_confirmed)
        self.assertFalse(StockBalance.objects.exists())

    def test_receipt_form_lists_only_storage_locations(self):
        order = self.make_order()
        StockLocation.objects.create(
            code="REC-SHELF",
            name="Receiving Shelf",
            location_type="Shelf",
        )
        self.client.force_login(self.employee)

        response = self.client.get(f"/orders/{order.pk}/receive/")

        self.assertContains(response, "REC-STORAGE")
        self.assertNotContains(response, "REC-SHELF")

    def test_receiving_pages_require_login(self):
        order = self.make_order()
        receipt = self.make_receipt(order)

        for url in (
            f"/orders/{order.pk}/receive/",
            f"/receipts/{receipt.pk}/",
            "/stock-locations/new/",
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login/", response.url)

    def test_confirmation_requires_post_and_repeated_post_is_safe(self):
        order = self.make_order()
        receipt = self.make_receipt(order)
        self.client.force_login(self.employee)
        url = f"/receipts/{receipt.pk}/confirm/"

        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertFalse(StockBalance.objects.exists())

        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(
            StockBalance.objects.get().on_hand_quantity, Decimal("10")
        )