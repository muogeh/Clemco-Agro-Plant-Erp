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


class QualityViewTests(ReceivingTestBase):

    def setUp(self):
        self.a = self.make_company("A")
        self.b = self.make_company("B")
        self.dept_a = Department.objects.create(company=self.a["company"], name="Quality", code="QUALITY")
        self.dept_b = Department.objects.create(company=self.b["company"], name="Quality", code="QUALITY")
        self.mgmt_a = Department.objects.create(company=self.a["company"], name="Management", code="MGMT")
        self.qc_a = self.make_employee(self.a, "qc_a", self.dept_a, "QC_OFFICER")
        self.qc_b = self.make_employee(self.b, "qc_b", self.dept_b, "QC_OFFICER")
        self.store_a = self.make_employee(self.a, "store_a", self.a["dept"], "WAREHOUSE_OFFICER")
        self.boss_a = self.make_employee(self.a, "boss_a", self.mgmt_a, "MANAGING_DIRECTOR")
        self.line_a = self.make_line(self.a, "A1")
        self.line_b = self.make_line(self.b, "B1")

    def make_line(self, ctx, tag, status="APPROVED", quantity="1000"):
        product = Product.objects.create(
            company=ctx["company"], category=ctx["category"],
            code=f"P{tag}", name=f"Soyabean {tag}", unit="KG",
        )
        order = PurchaseOrder.objects.create(
            company=ctx["company"], site=ctx["site"], supplier=ctx["supplier"],
            order_number=f"PO-{tag}", order_date=date.today(), status=status,
            created_by=self.qc_a if ctx is self.a else self.qc_b,
        ) if hasattr(self, "qc_a") and hasattr(self, "qc_b") else None
        return PurchaseOrderLine.objects.create(
            purchase_order=order, product=product,
            quantity=Decimal(quantity), unit_price=Decimal("500"),
        )

    def url(self, name, company, *args):
        return f"{reverse(name, args=args)}?company={company['company'].pk}"

    def data(self, line, number="QC-100", decision="ACCEPTED", accepted="500", rejected="0"):
        return {
            "purchase_order_line": line.pk, "inspection_number": number,
            "sample_reference": "", "moisture_percentage": "", "impurity_percentage": "",
            "damaged_material_percentage": "", "decision": decision,
            "accepted_quantity": accepted, "rejected_quantity": rejected, "remarks": "",
        }

    def pending(self, line, number="QC-PEND", user=None):
        return QualityInspection.objects.create(
            purchase_order_line=line, inspection_number=number,
            decision="PENDING", inspected_by=user or self.qc_a,
        )

    # ---- who may open the pages -------------------------------------------

    def test_qc_officer_sees_only_own_company_inspections(self):
        self.pending(self.line_a, "QC-OWN")
        self.pending(self.line_b, "QC-OTHER", user=self.qc_b)
        self.client.force_login(self.qc_a)
        response = self.client.get(self.url("quality:inspection_list", self.a))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "QC-OWN")
        self.assertNotContains(response, "QC-OTHER")

    def test_inventory_officer_is_refused(self):
        self.client.force_login(self.store_a)
        response = self.client.get(self.url("quality:inspection_list", self.a))
        self.assertEqual(response.status_code, 403)

    def test_superuser_must_choose_a_company(self):
        root = User.objects.create_superuser("root", password="x")
        self.client.force_login(root)
        self.assertEqual(self.client.get(reverse("quality:inspection_list")).status_code, 403)
        self.assertEqual(self.client.get(self.url("quality:inspection_list", self.a)).status_code, 200)

    def test_managing_director_can_view_but_not_record(self):
        self.client.force_login(self.boss_a)
        listing = self.client.get(self.url("quality:inspection_list", self.a))
        self.assertEqual(listing.status_code, 200)
        self.assertNotContains(listing, "Record Inspection")
        create_url = self.url("quality:inspection_create", self.a)
        self.assertEqual(self.client.get(create_url).status_code, 403)
        response = self.client.post(create_url, self.data(self.line_a))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(QualityInspection.objects.count(), 0)

    # ---- recording an inspection --------------------------------------------

    def test_qc_officer_can_record_an_accepted_inspection(self):
        self.client.force_login(self.qc_a)
        response = self.client.post(
            self.url("quality:inspection_create", self.a), self.data(self.line_a)
        )
        self.assertEqual(response.status_code, 302)
        inspection = QualityInspection.objects.get()
        self.assertEqual(inspection.decision, "ACCEPTED")
        self.assertEqual(inspection.inspected_by, self.qc_a)

    def test_line_of_another_company_is_refused(self):
        self.client.force_login(self.qc_a)
        response = self.client.post(
            self.url("quality:inspection_create", self.a), self.data(self.line_b)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(QualityInspection.objects.count(), 0)

    def test_line_of_a_draft_purchase_order_is_refused(self):
        draft_line = self.make_line(self.a, "A2", status="DRAFT")
        self.client.force_login(self.qc_a)
        response = self.client.post(
            self.url("quality:inspection_create", self.a), self.data(draft_line)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(QualityInspection.objects.count(), 0)

    def test_accepted_inspection_with_rejected_quantity_is_refused(self):
        self.client.force_login(self.qc_a)
        response = self.client.post(
            self.url("quality:inspection_create", self.a),
            self.data(self.line_a, accepted="500", rejected="100"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(QualityInspection.objects.count(), 0)

    def test_quantities_above_the_ordered_quantity_are_refused(self):
        self.client.force_login(self.qc_a)
        response = self.client.post(
            self.url("quality:inspection_create", self.a),
            self.data(self.line_a, accepted="1500"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(QualityInspection.objects.count(), 0)

    def test_accepted_material_can_then_be_weighed(self):
        self.client.force_login(self.qc_a)
        self.client.post(self.url("quality:inspection_create", self.a), self.data(self.line_a))
        inspection = QualityInspection.objects.get()
        ticket = WeighbridgeTicket(
            inspection=inspection, ticket_number="WB-1", vehicle_registration="ABC",
            driver_name="Driver", gross_weight=Decimal("700"), tare_weight=Decimal("200"),
            recorded_by=self.qc_a,
        )
        ticket.clean()

    # ---- deciding a pending inspection --------------------------------------

    def test_pending_inspection_can_be_decided(self):
        inspection = self.pending(self.line_a)
        self.client.force_login(self.qc_a)
        response = self.client.post(
            self.url("quality:inspection_edit", self.a, inspection.pk),
            self.data(self.line_a, number="QC-PEND", decision="PARTIAL", accepted="600", rejected="100"),
        )
        self.assertEqual(response.status_code, 302)
        inspection.refresh_from_db()
        self.assertEqual(inspection.decision, "PARTIAL")
        self.assertEqual(inspection.accepted_quantity, Decimal("600.000"))

    def test_decided_inspection_cannot_be_changed(self):
        inspection = QualityInspection.objects.create(
            purchase_order_line=self.line_a, inspection_number="QC-FINAL",
            decision="ACCEPTED", accepted_quantity=Decimal("500"), inspected_by=self.qc_a,
        )
        self.client.force_login(self.qc_a)
        edit_url = self.url("quality:inspection_edit", self.a, inspection.pk)
        self.assertEqual(self.client.get(edit_url).status_code, 302)
        response = self.client.post(
            edit_url,
            self.data(self.line_a, number="QC-FINAL", decision="REJECTED", accepted="0", rejected="500"),
        )
        self.assertEqual(response.status_code, 302)
        inspection.refresh_from_db()
        self.assertEqual(inspection.decision, "ACCEPTED")

    def test_officer_of_another_company_cannot_edit(self):
        inspection = self.pending(self.line_a)
        self.client.force_login(self.qc_b)
        response = self.client.post(
            self.url("quality:inspection_edit", self.b, inspection.pk),
            self.data(self.line_a, number="QC-PEND"),
        )
        self.assertEqual(response.status_code, 404)
        inspection.refresh_from_db()
        self.assertEqual(inspection.decision, "PENDING")
