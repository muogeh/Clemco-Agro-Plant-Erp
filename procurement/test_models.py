from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from inventory.models import Product
from procurement.models import PurchaseOrder, PurchaseOrderLine, Supplier
from receiving.test_workflow import ReceivingTestBase


class ProcurementModelTests(ReceivingTestBase):

    def setUp(self):
        self.a = self.make_company("A")
        self.b = self.make_company("B")
        self.user = self.make_employee(self.a, "buyer", self.a["dept"], "WAREHOUSE_OFFICER")

    def make_order(self, **overrides):
        values = dict(
            company=self.a["company"], site=self.a["site"], supplier=self.a["supplier"],
            order_number="PO-TEST-1", order_date=date.today(), created_by=self.user,
        )
        values.update(overrides)
        return PurchaseOrder(**values)

    def make_product(self, ctx, code="P1"):
        return Product.objects.create(
            company=ctx["company"], category=ctx["category"],
            code=code, name=f"Product {code}", unit="KG",
        )

    def test_supplier_name_must_be_unique_within_a_company(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Supplier.objects.create(company=self.a["company"], name="Supplier A")

    def test_same_supplier_name_is_allowed_in_another_company(self):
        Supplier.objects.create(company=self.b["company"], name="Supplier A")
        self.assertEqual(Supplier.objects.filter(name="Supplier A").count(), 2)

    def test_new_purchase_order_starts_as_draft(self):
        order = self.make_order()
        order.full_clean()
        order.save()
        self.assertEqual(order.status, "DRAFT")

    def test_order_cannot_use_a_supplier_from_another_company(self):
        order = self.make_order(supplier=self.b["supplier"])
        with self.assertRaises(ValidationError):
            order.clean()

    def test_order_cannot_use_a_site_from_another_company(self):
        order = self.make_order(site=self.b["site"])
        with self.assertRaises(ValidationError):
            order.clean()

    def test_order_number_must_be_unique(self):
        self.make_order().save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.make_order().save()

    def test_line_quantity_must_be_greater_than_zero(self):
        order = self.make_order()
        order.save()
        line = PurchaseOrderLine(
            purchase_order=order, product=self.make_product(self.a),
            quantity=Decimal("0"), unit_price=Decimal("10"),
        )
        with self.assertRaises(ValidationError):
            line.clean()

    def test_line_price_cannot_be_negative(self):
        order = self.make_order()
        order.save()
        line = PurchaseOrderLine(
            purchase_order=order, product=self.make_product(self.a),
            quantity=Decimal("5"), unit_price=Decimal("-1"),
        )
        with self.assertRaises(ValidationError):
            line.clean()

    def test_line_cannot_use_a_product_from_another_company(self):
        order = self.make_order()
        order.save()
        line = PurchaseOrderLine(
            purchase_order=order, product=self.make_product(self.b, code="PB"),
            quantity=Decimal("5"), unit_price=Decimal("10"),
        )
        with self.assertRaises(ValidationError):
            line.clean()

    def test_line_total_is_quantity_times_price(self):
        order = self.make_order()
        order.save()
        line = PurchaseOrderLine(
            purchase_order=order, product=self.make_product(self.a),
            quantity=Decimal("4.5"), unit_price=Decimal("200.00"),
        )
        self.assertEqual(line.total_amount, Decimal("900.000"))
