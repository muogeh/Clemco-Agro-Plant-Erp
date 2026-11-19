from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from inventory.models import Product
from procurement.models import PurchaseOrder, PurchaseOrderLine
from quality.models import QualityInspection
from receiving.test_workflow import ReceivingTestBase


class QualityInspectionModelTests(ReceivingTestBase):

    def setUp(self):
        self.ctx = self.make_company("A")
        self.user = self.make_employee(self.ctx, "qc1", self.ctx["dept"], "QC_OFFICER")
        product = Product.objects.create(
            company=self.ctx["company"], category=self.ctx["category"],
            code="SOY", name="Soyabean", unit="KG",
        )
        order = PurchaseOrder.objects.create(
            company=self.ctx["company"], site=self.ctx["site"], supplier=self.ctx["supplier"],
            order_number="PO-Q1", order_date=date.today(), created_by=self.user,
        )
        self.line = PurchaseOrderLine.objects.create(
            purchase_order=order, product=product,
            quantity=Decimal("1000"), unit_price=Decimal("500"),
        )

    def inspection(self, number="QC-1", **overrides):
        values = dict(
            purchase_order_line=self.line, inspection_number=number,
            inspected_by=self.user,
        )
        values.update(overrides)
        return QualityInspection(**values)

    def test_new_inspection_is_pending_until_qc_decides(self):
        item = self.inspection()
        item.save()
        self.assertEqual(item.decision, "PENDING")

    def test_valid_accepted_inspection_passes_validation(self):
        item = self.inspection(decision="ACCEPTED", accepted_quantity=Decimal("1000"))
        item.clean()

    def test_negative_quantities_are_refused(self):
        item = self.inspection(decision="ACCEPTED", accepted_quantity=Decimal("-1"))
        with self.assertRaises(ValidationError):
            item.clean()

    def test_inspection_cannot_exceed_the_ordered_quantity(self):
        item = self.inspection(
            decision="PARTIAL", accepted_quantity=Decimal("800"), rejected_quantity=Decimal("300"),
        )
        with self.assertRaises(ValidationError):
            item.clean()

    def test_fully_accepted_inspection_cannot_have_rejected_quantity(self):
        item = self.inspection(
            decision="ACCEPTED", accepted_quantity=Decimal("900"), rejected_quantity=Decimal("100"),
        )
        with self.assertRaises(ValidationError):
            item.clean()

    def test_rejected_inspection_cannot_have_accepted_quantity(self):
        item = self.inspection(
            decision="REJECTED", accepted_quantity=Decimal("10"), rejected_quantity=Decimal("990"),
        )
        with self.assertRaises(ValidationError):
            item.clean()

    def test_valid_rejected_inspection_passes_validation(self):
        item = self.inspection(decision="REJECTED", rejected_quantity=Decimal("1000"))
        item.clean()

    def test_partial_acceptance_needs_both_quantities(self):
        only_accepted = self.inspection(decision="PARTIAL", accepted_quantity=Decimal("500"))
        with self.assertRaises(ValidationError):
            only_accepted.clean()
        only_rejected = self.inspection(decision="PARTIAL", rejected_quantity=Decimal("500"))
        with self.assertRaises(ValidationError):
            only_rejected.clean()

    def test_valid_partial_acceptance_passes_validation(self):
        item = self.inspection(
            decision="PARTIAL", accepted_quantity=Decimal("700"), rejected_quantity=Decimal("300"),
        )
        item.clean()

    def test_inspection_number_must_be_unique(self):
        self.inspection("QC-DUP").save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.inspection("QC-DUP").save()

    def test_missing_order_line_does_not_crash_validation(self):
        item = QualityInspection(
            inspection_number="QC-NOLINE", inspected_by=self.user,
            decision="ACCEPTED", accepted_quantity=Decimal("5"),
        )
        item.clean()
