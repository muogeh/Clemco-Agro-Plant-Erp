from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse

from core.models import Department
from inventory.models import Product
from procurement.models import PurchaseOrder, PurchaseOrderLine
from quality.models import QualityInspection
from receiving.test_workflow import ReceivingTestBase
from weighbridge.models import WeighbridgeTicket


class WeighbridgeViewTests(ReceivingTestBase):

    def setUp(self):
        self.a = self.make_company("A")
        self.b = self.make_company("B")
        self.wb_a = Department.objects.create(company=self.a["company"], name="Weighbridge", code="WEIGHBRIDGE")
        self.wb_b = Department.objects.create(company=self.b["company"], name="Weighbridge", code="WEIGHBRIDGE")
        self.mgmt_a = Department.objects.create(company=self.a["company"], name="Management", code="MGMT")
        self.officer_a = self.make_employee(self.a, "wb_a", self.wb_a, "WEIGHBRIDGE_OFFICER")
        self.officer_b = self.make_employee(self.b, "wb_b", self.wb_b, "WEIGHBRIDGE_OFFICER")
        self.store_a = self.make_employee(self.a, "store_a", self.a["dept"], "WAREHOUSE_OFFICER")
        self.boss_a = self.make_employee(self.a, "boss_a", self.mgmt_a, "MANAGING_DIRECTOR")

    def make_inspection(self, ctx, tag, decision="ACCEPTED", quantity="10000"):
        user = self.officer_a if ctx is self.a else self.officer_b
        product = Product.objects.create(
            company=ctx["company"], category=ctx["category"],
            code=f"P{tag}", name=f"Soyabean {tag}", unit="KG",
        )
        order = PurchaseOrder.objects.create(
            company=ctx["company"], site=ctx["site"], supplier=ctx["supplier"],
            order_number=f"PO-{tag}", order_date=date.today(), status="APPROVED", created_by=user,
        )
        line = PurchaseOrderLine.objects.create(
            purchase_order=order, product=product,
            quantity=Decimal(quantity), unit_price=Decimal("500"),
        )
        accepted = Decimal(quantity) if decision == "ACCEPTED" else Decimal("0")
        if decision == "PARTIAL":
            accepted, rejected = Decimal("6000"), Decimal("4000")
        else:
            rejected = Decimal("0") if decision != "REJECTED" else Decimal(quantity)
        return QualityInspection.objects.create(
            purchase_order_line=line, inspection_number=f"QC-{tag}", decision=decision,
            accepted_quantity=accepted, rejected_quantity=rejected, inspected_by=user,
        )

    def url(self, name, ctx):
        return f"{reverse(name)}?company={ctx['company'].pk}"

    def data(self, inspection, number="WB-100", gross="14000", tare="4000"):
        return {
            "inspection": inspection.pk if inspection else "", "ticket_number": number,
            "vehicle_registration": "ABC-123", "driver_name": "Driver One",
            "gross_weight": gross, "tare_weight": tare, "remarks": "",
        }

    # ---- who may open the pages ---------------------------------------------

    def test_weighbridge_officer_sees_only_own_company_tickets(self):
        own = self.make_inspection(self.a, "A1")
        other = self.make_inspection(self.b, "B1")
        WeighbridgeTicket.objects.create(
            inspection=own, ticket_number="WB-OWN", vehicle_registration="X", driver_name="D",
            gross_weight=Decimal("14000"), tare_weight=Decimal("4000"), recorded_by=self.officer_a,
        )
        WeighbridgeTicket.objects.create(
            inspection=other, ticket_number="WB-OTHER", vehicle_registration="X", driver_name="D",
            gross_weight=Decimal("14000"), tare_weight=Decimal("4000"), recorded_by=self.officer_b,
        )
        self.client.force_login(self.officer_a)
        response = self.client.get(self.url("weighbridge:ticket_list", self.a))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WB-OWN")
        self.assertNotContains(response, "WB-OTHER")

    def test_inventory_officer_is_refused(self):
        self.client.force_login(self.store_a)
        self.assertEqual(self.client.get(self.url("weighbridge:ticket_list", self.a)).status_code, 403)

    def test_superuser_must_choose_a_company(self):
        root = User.objects.create_superuser("root", password="x")
        self.client.force_login(root)
        self.assertEqual(self.client.get(reverse("weighbridge:ticket_list")).status_code, 403)
        self.assertEqual(self.client.get(self.url("weighbridge:ticket_list", self.a)).status_code, 200)

    def test_managing_director_can_view_but_not_record(self):
        inspection = self.make_inspection(self.a, "A1")
        self.client.force_login(self.boss_a)
        listing = self.client.get(self.url("weighbridge:ticket_list", self.a))
        self.assertEqual(listing.status_code, 200)
        self.assertNotContains(listing, "Record Ticket")
        create_url = self.url("weighbridge:ticket_create", self.a)
        self.assertEqual(self.client.get(create_url).status_code, 403)
        self.assertEqual(self.client.post(create_url, self.data(inspection)).status_code, 403)
        self.assertEqual(WeighbridgeTicket.objects.count(), 0)

    # ---- recording a ticket -------------------------------------------------

    def test_officer_records_a_ticket_and_net_weight_is_calculated(self):
        inspection = self.make_inspection(self.a, "A1")
        self.client.force_login(self.officer_a)
        response = self.client.post(self.url("weighbridge:ticket_create", self.a), self.data(inspection))
        self.assertEqual(response.status_code, 302)
        ticket = WeighbridgeTicket.objects.get()
        self.assertEqual(ticket.net_weight, Decimal("10000.000"))
        self.assertEqual(ticket.recorded_by, self.officer_a)

    def test_partly_accepted_material_can_be_weighed(self):
        inspection = self.make_inspection(self.a, "A1", decision="PARTIAL")
        self.client.force_login(self.officer_a)
        response = self.client.post(self.url("weighbridge:ticket_create", self.a), self.data(inspection, gross="9000", tare="3000"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(WeighbridgeTicket.objects.count(), 1)

    def test_pending_and_rejected_material_cannot_be_weighed(self):
        pending = self.make_inspection(self.a, "A1", decision="PENDING")
        rejected = self.make_inspection(self.a, "A2", decision="REJECTED")
        self.client.force_login(self.officer_a)
        for inspection in (pending, rejected):
            response = self.client.post(self.url("weighbridge:ticket_create", self.a), self.data(inspection))
            self.assertEqual(response.status_code, 200)
        self.assertEqual(WeighbridgeTicket.objects.count(), 0)

    def test_inspection_of_another_company_is_refused(self):
        other = self.make_inspection(self.b, "B1")
        self.client.force_login(self.officer_a)
        response = self.client.post(self.url("weighbridge:ticket_create", self.a), self.data(other))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WeighbridgeTicket.objects.count(), 0)

    def test_material_cannot_be_weighed_twice(self):
        inspection = self.make_inspection(self.a, "A1")
        self.client.force_login(self.officer_a)
        url = self.url("weighbridge:ticket_create", self.a)
        self.assertEqual(self.client.post(url, self.data(inspection, "WB-1")).status_code, 302)
        response = self.client.post(url, self.data(inspection, "WB-2"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WeighbridgeTicket.objects.count(), 1)

    def test_tare_not_below_gross_is_refused(self):
        inspection = self.make_inspection(self.a, "A1")
        self.client.force_login(self.officer_a)
        response = self.client.post(
            self.url("weighbridge:ticket_create", self.a), self.data(inspection, gross="4000", tare="4000")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WeighbridgeTicket.objects.count(), 0)

    def test_non_numeric_weight_shows_an_error_and_does_not_crash(self):
        inspection = self.make_inspection(self.a, "A1")
        self.client.force_login(self.officer_a)
        response = self.client.post(
            self.url("weighbridge:ticket_create", self.a), self.data(inspection, gross="abc")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WeighbridgeTicket.objects.count(), 0)

    def test_missing_inspection_shows_an_error_and_does_not_crash(self):
        self.client.force_login(self.officer_a)
        response = self.client.post(self.url("weighbridge:ticket_create", self.a), self.data(None))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WeighbridgeTicket.objects.count(), 0)

    def test_weighed_material_is_ready_for_the_warehouse(self):
        inspection = self.make_inspection(self.a, "A1")
        self.client.force_login(self.officer_a)
        self.client.post(self.url("weighbridge:ticket_create", self.a), self.data(inspection))
        listing = self.client.get(self.url("weighbridge:ticket_list", self.a))
        self.assertContains(listing, "Waiting for warehouse")

    # ---- dashboard -----------------------------------------------------------

    def test_dashboard_links_to_weighbridge_only_for_permitted_staff(self):
        link = self.url("weighbridge:ticket_list", self.a)
        self.client.force_login(self.officer_a)
        self.assertContains(self.client.get(reverse("dashboard")), link)
        self.client.force_login(self.store_a)
        self.assertNotContains(self.client.get(reverse("dashboard")), link)
