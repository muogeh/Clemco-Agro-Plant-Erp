from decimal import Decimal
from datetime import date

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from core.models import Company, Department, EmployeeProfile, Role, Site, Warehouse
from inventory.models import Product, ProductCategory, StockBalance, StockMovement
from procurement.models import PurchaseOrder, PurchaseOrderLine, Supplier
from quality.models import QualityInspection
from receiving.forms import GoodsReceiptForm
from receiving.models import GoodsReceipt
from receiving.services import confirm_goods_receipt
from weighbridge.models import WeighbridgeTicket


class ReceivingTestBase(TestCase):
    """Builds one small, complete company. Uses a temporary test database only."""

    def make_company(self, label="A"):
        company = Company.objects.create(name=f"Test Company {label}")
        site = Site.objects.create(
            company=company, name=f"Factory {label}", code=f"F{label}",
            site_type=Site.SiteType.FACTORY,
        )
        warehouse = Warehouse.objects.create(site=site, name=f"Store {label}", code=f"W{label}")
        inventory_dept = Department.objects.create(company=company, name="Inventory", code="INVENTORY")
        category = ProductCategory.objects.create(company=company, name="Grain", code="GRAIN")
        supplier = Supplier.objects.create(company=company, name=f"Supplier {label}")
        return {
            "company": company, "site": site, "warehouse": warehouse,
            "dept": inventory_dept, "category": category, "supplier": supplier,
        }

    def make_receipt(self, ctx, unit="KG", line_qty="50000", decision="ACCEPTED",
                     accepted="20000", rejected="0", gross="32000", tare="12000",
                     received="20000", tag="1"):
        """A draft receipt with a net weight of (gross - tare) kg."""
        user = self.make_employee(
            ctx, f"clerk{ctx['company'].pk}{tag}", ctx["dept"], "WAREHOUSE_OFFICER"
        )
        product = Product.objects.create(
            company=ctx["company"], category=ctx["category"],
            code=f"SOY{tag}", name=f"Soyabean {tag}", unit=unit,
        )
        order = PurchaseOrder.objects.create(
            company=ctx["company"], site=ctx["site"], supplier=ctx["supplier"],
            order_number=f"PO-{ctx['company'].pk}-{tag}", order_date=date.today(),
            status=PurchaseOrder.Status.APPROVED, created_by=user,
        )
        line = PurchaseOrderLine.objects.create(
            purchase_order=order, product=product,
            quantity=Decimal(line_qty), unit_price=Decimal("500.00"),
        )
        inspection = QualityInspection.objects.create(
            purchase_order_line=line, inspection_number=f"QC-{ctx['company'].pk}-{tag}",
            decision=decision, accepted_quantity=Decimal(accepted),
            rejected_quantity=Decimal(rejected), inspected_by=user,
        )
        ticket = WeighbridgeTicket.objects.create(
            inspection=inspection, ticket_number=f"WB-{ctx['company'].pk}-{tag}",
            vehicle_registration="ABC123", driver_name="Driver",
            gross_weight=Decimal(gross), tare_weight=Decimal(tare), recorded_by=user,
        )
        receipt = GoodsReceipt.objects.create(
            weighbridge_ticket=ticket, warehouse=ctx["warehouse"],
            storage_location="Section 1", received_quantity=Decimal(received),
            received_by=user,
        )
        return receipt, product, user

    def make_employee(self, ctx, username, dept, role_code):
        role, _ = Role.objects.get_or_create(
            company=ctx["company"], code=role_code, defaults={"name": role_code}
        )
        user = User.objects.create_user(username, password="x")
        EmployeeProfile.objects.create(
            user=user, company=ctx["company"], site=ctx["site"], department=dept,
            role=role, employee_number=f"E-{username}", job_title="Test",
        )
        return user


class ConfirmGoodsReceiptServiceTests(ReceivingTestBase):

    def setUp(self):
        self.ctx = self.make_company("A")

    def test_draft_receipt_does_not_update_stock(self):
        self.make_receipt(self.ctx)
        self.assertEqual(StockBalance.objects.count(), 0)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_confirm_posts_stock_once_with_audit_trail(self):
        receipt, product, user = self.make_receipt(self.ctx)
        confirm_goods_receipt(receipt.pk, user)
        balance = StockBalance.objects.get(product=product, warehouse=self.ctx["warehouse"])
        self.assertEqual(balance.quantity, Decimal("20000.000"))
        movement = StockMovement.objects.get()
        self.assertEqual(movement.movement_type, "RECEIPT")
        self.assertEqual(movement.reference_number, receipt.weighbridge_ticket.ticket_number)
        self.assertEqual(movement.created_by, user)
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, "CONFIRMED")

    def test_receipt_cannot_be_posted_twice(self):
        receipt, product, user = self.make_receipt(self.ctx)
        confirm_goods_receipt(receipt.pk, user)
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(StockMovement.objects.count(), 1)
        self.assertEqual(
            StockBalance.objects.get(product=product).quantity, Decimal("20000.000")
        )

    def test_rejected_material_never_enters_inventory(self):
        receipt, product, user = self.make_receipt(
            self.ctx, decision="REJECTED", accepted="0", rejected="20000"
        )
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(StockMovement.objects.count(), 0)
        self.assertEqual(StockBalance.objects.count(), 0)

    def test_warehouse_quantity_cannot_exceed_net_weight(self):
        receipt, product, user = self.make_receipt(self.ctx, received="20001")
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_net_weight_cannot_exceed_qc_accepted_quantity(self):
        receipt, product, user = self.make_receipt(self.ctx, accepted="15000")
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_partial_acceptance_posts_only_what_warehouse_received(self):
        receipt, product, user = self.make_receipt(
            self.ctx, decision="PARTIAL", accepted="20000", rejected="5000",
            received="19500",
        )
        confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(
            StockBalance.objects.get(product=product).quantity, Decimal("19500.000")
        )

    def test_ton_product_converts_kilograms_to_tons(self):
        receipt, product, user = self.make_receipt(
            self.ctx, unit="TON", line_qty="50", accepted="20", received="20"
        )
        confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(
            StockBalance.objects.get(product=product).quantity, Decimal("20.000")
        )

    def test_ton_product_blocks_quantity_above_net_tons(self):
        receipt, product, user = self.make_receipt(
            self.ctx, unit="TON", line_qty="50", accepted="20", received="21"
        )
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_unsupported_unit_is_refused(self):
        receipt, product, user = self.make_receipt(self.ctx, unit="BAG")
        with self.assertRaises(ValidationError):
            confirm_goods_receipt(receipt.pk, user)
        self.assertEqual(StockMovement.objects.count(), 0)


class GoodsReceiptFormTests(ReceivingTestBase):

    def test_form_only_offers_qc_approved_tickets_of_own_company(self):
        ctx_a = self.make_company("A")
        ctx_b = self.make_company("B")
        approved, _, _ = self.make_receipt(ctx_a, tag="1")
        approved.delete()  # leave the ticket without a receipt
        rejected, _, _ = self.make_receipt(
            ctx_a, tag="2", decision="REJECTED", accepted="0", rejected="20000"
        )
        rejected.delete()
        other, _, _ = self.make_receipt(ctx_b, tag="3")
        other.delete()
        form = GoodsReceiptForm(company=ctx_a["company"])
        numbers = set(form.fields["weighbridge_ticket"].queryset.values_list("ticket_number", flat=True))
        self.assertEqual(numbers, {f"WB-{ctx_a['company'].pk}-1"})


class ReceivingViewAccessTests(ReceivingTestBase):

    def setUp(self):
        self.ctx_a = self.make_company("A")
        self.ctx_b = self.make_company("B")
        self.superuser = User.objects.create_superuser("root", password="x")

    def list_url(self, company):
        return f"{reverse('receiving:goods_receipt_list')}?company={company.pk}"

    def test_superuser_can_open_list_with_company(self):
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(self.list_url(self.ctx_a["company"])).status_code, 200)

    def test_superuser_without_company_is_refused(self):
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(reverse("receiving:goods_receipt_list")).status_code, 403)

    def test_employee_outside_inventory_department_is_refused(self):
        finance = Department.objects.create(company=self.ctx_a["company"], name="Finance", code="FINANCE")
        user = self.make_employee(self.ctx_a, "finmgr", finance, "FINANCE_MANAGER")
        self.client.force_login(user)
        self.assertEqual(self.client.get(self.list_url(self.ctx_a["company"])).status_code, 403)

    def test_warehouse_officer_in_inventory_department_can_open_list(self):
        user = self.make_employee(self.ctx_a, "store1", self.ctx_a["dept"], "WAREHOUSE_OFFICER")
        self.client.force_login(user)
        self.assertEqual(self.client.get(self.list_url(self.ctx_a["company"])).status_code, 200)

    def test_user_from_other_company_cannot_confirm_receipt(self):
        receipt, product, _ = self.make_receipt(self.ctx_a)
        outsider = self.make_employee(self.ctx_b, "store_b", self.ctx_b["dept"], "WAREHOUSE_OFFICER")
        self.client.force_login(outsider)
        response = self.client.post(reverse("receiving:goods_receipt_confirm", args=[receipt.pk]))
        self.assertEqual(response.status_code, 403)
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, "DRAFT")
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_own_company_officer_can_confirm_receipt(self):
        receipt, product, _ = self.make_receipt(self.ctx_a)
        officer = self.make_employee(self.ctx_a, "store_a", self.ctx_a["dept"], "WAREHOUSE_OFFICER")
        self.client.force_login(officer)
        response = self.client.post(reverse("receiving:goods_receipt_confirm", args=[receipt.pk]))
        self.assertEqual(response.status_code, 302)
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, "CONFIRMED")
        self.assertEqual(StockMovement.objects.count(), 1)
