from decimal import Decimal

from django.core.exceptions import ValidationError

from inventory.models import StockBalance, StockMovement
from quality.models import QualityInspection
from receiving.models import GoodsReceipt
from receiving.services import confirm_goods_receipt
from receiving.test_workflow import ReceivingTestBase
from weighbridge.models import WeighbridgeTicket


class PurchaseOrderReconciliationTests(ReceivingTestBase):
    """Rules that need the newer receiving service (purchase-order totals)."""

    def setUp(self):
        self.ctx = self.make_company("A")

    def second_receipt_on_same_line(self, first_receipt, user, received="20000"):
        line = first_receipt.weighbridge_ticket.inspection.purchase_order_line
        inspection = QualityInspection.objects.create(
            purchase_order_line=line, inspection_number="QC-SECOND",
            decision="ACCEPTED", accepted_quantity=Decimal("20000"),
            rejected_quantity=Decimal("0"), inspected_by=user,
        )
        ticket = WeighbridgeTicket.objects.create(
            inspection=inspection, ticket_number="WB-SECOND",
            vehicle_registration="XYZ789", driver_name="Driver 2",
            gross_weight=Decimal("32000"), tare_weight=Decimal("12000"),
            recorded_by=user,
        )
        return GoodsReceipt.objects.create(
            weighbridge_ticket=ticket, warehouse=self.ctx["warehouse"],
            storage_location="Section 2", received_quantity=Decimal(received),
            received_by=user,
        )

    def test_total_received_cannot_exceed_order_line_quantity(self):
        first, product, user = self.make_receipt(self.ctx, line_qty="30000")
        confirm_goods_receipt(first.pk, user)
        second = self.second_receipt_on_same_line(first, user)
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(second.pk, user)
        self.assertEqual(StockMovement.objects.count(), 1)
        self.assertEqual(
            StockBalance.objects.get(product=product).quantity, Decimal("20000.000")
        )

    def test_order_becomes_partial_then_completed(self):
        first, product, user = self.make_receipt(self.ctx, line_qty="40000")
        confirm_goods_receipt(first.pk, user)
        order = first.weighbridge_ticket.inspection.purchase_order_line.purchase_order
        order.refresh_from_db()
        self.assertEqual(order.status, "PARTIAL")
        second = self.second_receipt_on_same_line(first, user)
        confirm_goods_receipt(second.pk, user)
        order.refresh_from_db()
        self.assertEqual(order.status, "COMPLETED")

    def test_draft_purchase_order_cannot_receive_goods(self):
        receipt, product, user = self.make_receipt(self.ctx)
        order = receipt.weighbridge_ticket.inspection.purchase_order_line.purchase_order
        order.status = "DRAFT"
        order.save()
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_user_without_inventory_access_cannot_post_stock(self):
        receipt, product, _ = self.make_receipt(self.ctx)
        finance = self.make_company("F")  # unrelated company: no access to company A
        outsider = self.make_employee(
            finance, "outsider_finance", finance["dept"], "WAREHOUSE_OFFICER"
        )
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, outsider)
        self.assertEqual(StockMovement.objects.count(), 0)
