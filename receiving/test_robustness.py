from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse

from inventory.models import StockMovement
from receiving.models import GoodsReceipt
from receiving.test_workflow import ReceivingTestBase


class ReceiptFormRobustnessTests(ReceivingTestBase):
    """Saving a draft receipt must work, and bad input must show errors, not crash."""

    def setUp(self):
        self.ctx = self.make_company("A")
        self.root = User.objects.create_superuser("root", password="x")
        self.officer = self.make_employee(
            self.ctx, "store1", self.ctx["dept"], "WAREHOUSE_OFFICER"
        )

    def free_ticket(self):
        """A weighbridge ticket (net 20000 kg) that has no receipt yet."""
        receipt, product, user = self.make_receipt(self.ctx)
        ticket = receipt.weighbridge_ticket
        receipt.delete()
        return ticket

    def data(self, ticket="", quantity="20000"):
        return {
            "weighbridge_ticket": ticket.pk if ticket else "",
            "warehouse": self.ctx["warehouse"].pk,
            "storage_location": "Section A",
            "received_quantity": quantity,
            "remarks": "",
        }

    def page_url(self):
        return f"{reverse('receiving:goods_receipt_create')}?company={self.ctx['company'].pk}"

    def test_admin_saves_a_draft_and_records_who_received_it(self):
        ticket = self.free_ticket()
        self.client.force_login(self.root)
        response = self.client.post(
            reverse("admin:receiving_goodsreceipt_add"), self.data(ticket)
        )
        self.assertEqual(response.status_code, 302)
        receipt = GoodsReceipt.objects.get()
        self.assertEqual(receipt.received_by, self.root)
        self.assertEqual(receipt.status, "DRAFT")
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_admin_without_a_ticket_shows_an_error(self):
        self.client.force_login(self.root)
        response = self.client.post(reverse("admin:receiving_goodsreceipt_add"), self.data())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GoodsReceipt.objects.count(), 0)

    def test_admin_quantity_above_net_weight_shows_an_error(self):
        ticket = self.free_ticket()
        self.client.force_login(self.root)
        response = self.client.post(
            reverse("admin:receiving_goodsreceipt_add"), self.data(ticket, "20001")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GoodsReceipt.objects.count(), 0)

    def test_page_saves_a_draft_without_changing_stock(self):
        ticket = self.free_ticket()
        self.client.force_login(self.officer)
        response = self.client.post(self.page_url(), self.data(ticket))
        self.assertEqual(response.status_code, 302)
        receipt = GoodsReceipt.objects.get()
        self.assertEqual(receipt.received_by, self.officer)
        self.assertEqual(receipt.status, "DRAFT")
        self.assertEqual(receipt.received_quantity, Decimal("20000.000"))
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_page_without_a_ticket_shows_an_error(self):
        self.client.force_login(self.officer)
        response = self.client.post(self.page_url(), self.data())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GoodsReceipt.objects.count(), 0)

    def test_page_with_a_non_numeric_quantity_shows_an_error(self):
        ticket = self.free_ticket()
        self.client.force_login(self.officer)
        response = self.client.post(self.page_url(), self.data(ticket, "abc"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GoodsReceipt.objects.count(), 0)

    def test_page_refuses_a_ticket_of_another_company(self):
        other = self.make_company("B")
        receipt, product, user = self.make_receipt(other, tag="9")
        ticket = receipt.weighbridge_ticket
        receipt.delete()
        self.client.force_login(self.officer)
        response = self.client.post(self.page_url(), self.data(ticket))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GoodsReceipt.objects.count(), 0)
