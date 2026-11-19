from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from inventory.models import Product
from procurement.models import PurchaseOrder, PurchaseOrderLine
from quality.models import QualityInspection
from receiving.test_workflow import ReceivingTestBase
from weighbridge.models import WeighbridgeTicket


class WeighbridgeTicketModelTests(ReceivingTestBase):
    """Quality Control approves first; only then can the weighbridge record a ticket."""

    def setUp(self):
        self.ctx = self.make_company("A")
        self.user = self.make_employee(self.ctx, "wb1", self.ctx["dept"], "WEIGHBRIDGE_OFFICER")
        product = Product.objects.create(
            company=self.ctx["company"], category=self.ctx["category"],
            code="SOY", name="Soyabean", unit="KG",
        )
        order = PurchaseOrder.objects.create(
            company=self.ctx["company"], site=self.ctx["site"], supplier=self.ctx["supplier"],
            order_number="PO-W1", order_date=date.today(), created_by=self.user,
        )
        self.line = PurchaseOrderLine.objects.create(
            purchase_order=order, product=product,
            quantity=Decimal("50000"), unit_price=Decimal("500"),
        )

    def inspection(self, decision="ACCEPTED", number="QC-1"):
        accepted = Decimal("20000") if decision in ("ACCEPTED", "PARTIAL") else Decimal("0")
        rejected = Decimal("5000") if decision in ("PARTIAL", "REJECTED") else Decimal("0")
        return QualityInspection.objects.create(
            purchase_order_line=self.line, inspection_number=number, decision=decision,
            accepted_quantity=accepted, rejected_quantity=rejected, inspected_by=self.user,
        )

    def ticket(self, inspection, number="WB-1", gross="32000", tare="12000"):
        return WeighbridgeTicket(
            inspection=inspection, ticket_number=number, vehicle_registration="ABC123",
            driver_name="Driver", gross_weight=Decimal(gross), tare_weight=Decimal(tare),
            recorded_by=self.user,
        )

    def test_net_weight_is_gross_minus_tare(self):
        ticket = self.ticket(self.inspection())
        ticket.save()
        ticket.refresh_from_db()
        self.assertEqual(ticket.net_weight, Decimal("20000.000"))

    def test_net_weight_cannot_be_set_by_hand(self):
        ticket = self.ticket(self.inspection())
        ticket.net_weight = Decimal("99999")
        ticket.save()
        ticket.refresh_from_db()
        self.assertEqual(ticket.net_weight, Decimal("20000.000"))

    def test_accepted_material_can_be_weighed(self):
        self.ticket(self.inspection("ACCEPTED")).clean()

    def test_partially_accepted_material_can_be_weighed(self):
        self.ticket(self.inspection("PARTIAL")).clean()

    def test_pending_material_cannot_be_weighed(self):
        with self.assertRaises(ValidationError):
            self.ticket(self.inspection("PENDING")).clean()

    def test_rejected_material_cannot_be_weighed(self):
        with self.assertRaises(ValidationError):
            self.ticket(self.inspection("REJECTED")).clean()

    def test_tare_must_be_less_than_gross(self):
        with self.assertRaises(ValidationError):
            self.ticket(self.inspection(), gross="10000", tare="10000").clean()

    def test_tare_cannot_be_negative(self):
        with self.assertRaises(ValidationError):
            self.ticket(self.inspection(), tare="-5").clean()

    def test_gross_must_be_greater_than_zero(self):
        with self.assertRaises(ValidationError):
            self.ticket(self.inspection(), gross="0", tare="0").clean()

    def test_one_inspection_gets_only_one_ticket(self):
        inspection = self.inspection()
        self.ticket(inspection, number="WB-1").save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.ticket(inspection, number="WB-2").save()

    def test_ticket_number_must_be_unique(self):
        self.ticket(self.inspection(number="QC-1"), number="WB-SAME").save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.ticket(self.inspection(number="QC-2"), number="WB-SAME").save()
