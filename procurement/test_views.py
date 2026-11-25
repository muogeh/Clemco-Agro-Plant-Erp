from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse

from core.models import Department
from inventory.models import Product
from procurement.models import PurchaseOrder, PurchaseOrderLine, Supplier
from quality.forms import QualityInspectionForm
from receiving.test_workflow import ReceivingTestBase


class ProcurementViewTests(ReceivingTestBase):

    def setUp(self):
        self.a = self.make_company("A")
        self.b = self.make_company("B")
        self.proc_a = Department.objects.create(company=self.a["company"], name="Procurement", code="PROC_LOG")
        self.proc_b = Department.objects.create(company=self.b["company"], name="Procurement", code="PROC_LOG")
        self.mgmt_a = Department.objects.create(company=self.a["company"], name="Management", code="MGMT")
        self.buyer_a = self.make_employee(self.a, "buyer_a", self.proc_a, "STAFF")
        self.head_a = self.make_employee(self.a, "head_a", self.proc_a, "DEPARTMENT_MANAGER")
        self.head_b = self.make_employee(self.b, "head_b", self.proc_b, "DEPARTMENT_MANAGER")
        self.store_a = self.make_employee(self.a, "store_a", self.a["dept"], "WAREHOUSE_OFFICER")
        self.boss_a = self.make_employee(self.a, "boss_a", self.mgmt_a, "MANAGING_DIRECTOR")
        self.soy_a = self.product(self.a, "SOY")
        self.maize_a = self.product(self.a, "MAIZE")
        self.soy_b = self.product(self.b, "SOYB")

    # ---- helpers -------------------------------------------------------------

    def product(self, ctx, code):
        return Product.objects.create(
            company=ctx["company"], category=ctx["category"], code=code, name=code.title(), unit="KG",
        )

    def url(self, name, ctx, *args):
        return f"{reverse(name, args=args)}?company={ctx['company'].pk}"

    def order(self, creator, ctx=None, status="DRAFT", number="PO-T-1"):
        ctx = ctx or self.a
        order = PurchaseOrder.objects.create(
            company=ctx["company"], site=ctx["site"], supplier=ctx["supplier"],
            order_number=number, order_date=date.today(), status=status, created_by=creator,
        )
        PurchaseOrderLine.objects.create(
            purchase_order=order, product=self.soy_a if ctx is self.a else self.soy_b,
            quantity=Decimal("1000"), unit_price=Decimal("500"),
        )
        return order

    def form_data(self, ctx=None, lines=None, **overrides):
        ctx = ctx or self.a
        lines = [(self.soy_a.pk, "1000", "500")] if lines is None else lines
        data = {
            "supplier": ctx["supplier"].pk, "site": ctx["site"].pk,
            "order_date": date.today().isoformat(), "expected_delivery_date": "", "notes": "",
            "lines-TOTAL_FORMS": str(max(len(lines), 1) + 2), "lines-INITIAL_FORMS": "0",
            "lines-MIN_NUM_FORMS": "0", "lines-MAX_NUM_FORMS": "1000",
        }
        for index in range(max(len(lines), 1) + 2):
            data[f"lines-{index}-product"] = ""
            data[f"lines-{index}-quantity"] = ""
            data[f"lines-{index}-unit_price"] = ""
        for index, (product, quantity, price) in enumerate(lines):
            data[f"lines-{index}-product"] = product
            data[f"lines-{index}-quantity"] = quantity
            data[f"lines-{index}-unit_price"] = price
        data.update(overrides)
        return data

    def login(self, user):
        self.client.force_login(user)

    # ---- who may open the pages ----------------------------------------------

    def test_staff_sees_only_own_company_orders(self):
        self.order(self.buyer_a, self.a, number="PO-OWN")
        other_user = self.make_employee(self.b, "buyer_b", self.proc_b, "STAFF")
        self.order(other_user, self.b, number="PO-OTHER")
        self.login(self.buyer_a)
        response = self.client.get(self.url("procurement:order_list", self.a))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PO-OWN")
        self.assertNotContains(response, "PO-OTHER")

    def test_inventory_officer_is_refused(self):
        self.login(self.store_a)
        self.assertEqual(self.client.get(self.url("procurement:order_list", self.a)).status_code, 403)

    def test_superuser_must_choose_a_company(self):
        root = User.objects.create_superuser("root", password="x")
        self.login(root)
        self.assertEqual(self.client.get(reverse("procurement:order_list")).status_code, 403)
        self.assertEqual(self.client.get(self.url("procurement:order_list", self.a)).status_code, 200)

    def test_managing_director_can_view_but_not_create(self):
        self.login(self.boss_a)
        listing = self.client.get(self.url("procurement:order_list", self.a))
        self.assertEqual(listing.status_code, 200)
        self.assertNotContains(listing, "New Purchase Order")
        create_url = self.url("procurement:order_create", self.a)
        self.assertEqual(self.client.get(create_url).status_code, 403)
        self.assertEqual(self.client.post(create_url, self.form_data()).status_code, 403)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    # ---- suppliers -------------------------------------------------------------

    def supplier_data(self, name="New Farmers Ltd"):
        return {"name": name, "contact_person": "", "phone": "", "email": "", "address": "", "is_active": "on"}

    def test_staff_adds_a_supplier(self):
        self.login(self.buyer_a)
        response = self.client.post(self.url("procurement:supplier_create", self.a), self.supplier_data())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Supplier.objects.filter(company=self.a["company"], name="New Farmers Ltd").exists())

    def test_duplicate_supplier_name_shows_an_error_and_does_not_crash(self):
        self.login(self.buyer_a)
        response = self.client.post(
            self.url("procurement:supplier_create", self.a), self.supplier_data("supplier a")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Supplier.objects.filter(company=self.a["company"]).count(), 1)

    def test_same_supplier_name_is_allowed_in_another_company(self):
        self.login(self.buyer_a)
        response = self.client.post(
            self.url("procurement:supplier_create", self.a), self.supplier_data("Supplier B")
        )
        self.assertEqual(response.status_code, 302)

    def test_supplier_can_be_edited_but_not_across_companies(self):
        self.login(self.buyer_a)
        own = self.a["supplier"]
        response = self.client.post(
            self.url("procurement:supplier_edit", self.a, own.pk), self.supplier_data("Renamed Supplier")
        )
        self.assertEqual(response.status_code, 302)
        own.refresh_from_db()
        self.assertEqual(own.name, "Renamed Supplier")
        other = self.b["supplier"]
        response = self.client.post(
            self.url("procurement:supplier_edit", self.a, other.pk), self.supplier_data("Hacked")
        )
        self.assertEqual(response.status_code, 404)

    # ---- creating an order -------------------------------------------------------

    def test_order_is_saved_as_a_draft_with_lines_and_an_automatic_number(self):
        self.login(self.buyer_a)
        lines = [(self.soy_a.pk, "1000", "500"), (self.maize_a.pk, "200", "300")]
        response = self.client.post(self.url("procurement:order_create", self.a), self.form_data(lines=lines))
        self.assertEqual(response.status_code, 302)
        order = PurchaseOrder.objects.get()
        self.assertEqual(order.status, "DRAFT")
        self.assertEqual(order.created_by, self.buyer_a)
        self.assertEqual(order.company, self.a["company"])
        self.assertTrue(order.order_number.startswith("PO-"))
        self.assertEqual(order.lines.count(), 2)
        self.assertEqual(order.total_amount, Decimal("560000"))

    def test_order_numbers_are_different(self):
        self.login(self.buyer_a)
        url = self.url("procurement:order_create", self.a)
        self.client.post(url, self.form_data())
        self.client.post(url, self.form_data())
        numbers = list(PurchaseOrder.objects.values_list("order_number", flat=True))
        self.assertEqual(len(numbers), 2)
        self.assertEqual(len(set(numbers)), 2)

    def test_order_without_lines_is_refused(self):
        self.login(self.buyer_a)
        response = self.client.post(self.url("procurement:order_create", self.a), self.form_data(lines=[]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_product_of_another_company_is_refused(self):
        self.login(self.buyer_a)
        response = self.client.post(
            self.url("procurement:order_create", self.a),
            self.form_data(lines=[(self.soy_b.pk, "10", "5")]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_supplier_of_another_company_is_refused(self):
        self.login(self.buyer_a)
        response = self.client.post(
            self.url("procurement:order_create", self.a),
            self.form_data(supplier=self.b["supplier"].pk),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_zero_quantity_is_refused(self):
        self.login(self.buyer_a)
        response = self.client.post(
            self.url("procurement:order_create", self.a),
            self.form_data(lines=[(self.soy_a.pk, "0", "500")]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_non_numeric_quantity_shows_an_error_and_does_not_crash(self):
        self.login(self.buyer_a)
        response = self.client.post(
            self.url("procurement:order_create", self.a),
            self.form_data(lines=[(self.soy_a.pk, "abc", "500")]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_the_same_product_twice_on_one_order_is_refused(self):
        self.login(self.buyer_a)
        response = self.client.post(
            self.url("procurement:order_create", self.a),
            self.form_data(lines=[(self.soy_a.pk, "10", "5"), (self.soy_a.pk, "20", "5")]),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    def test_delivery_date_before_the_order_date_is_refused(self):
        self.login(self.buyer_a)
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        response = self.client.post(
            self.url("procurement:order_create", self.a),
            self.form_data(expected_delivery_date=yesterday),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PurchaseOrder.objects.count(), 0)

    # ---- editing and cancelling ---------------------------------------------------

    def test_a_draft_can_be_edited(self):
        order = self.order(self.buyer_a)
        line = order.lines.get()
        self.login(self.buyer_a)
        data = self.form_data(lines=[])
        data.update({
            "lines-TOTAL_FORMS": "3", "lines-INITIAL_FORMS": "1",
            "lines-0-id": line.pk, "lines-0-purchase_order": order.pk,
            "lines-0-product": self.soy_a.pk, "lines-0-quantity": "2500", "lines-0-unit_price": "500",
        })
        response = self.client.post(self.url("procurement:order_edit", self.a, order.pk), data)
        self.assertEqual(response.status_code, 302)
        line.refresh_from_db()
        self.assertEqual(line.quantity, Decimal("2500.000"))

    def test_an_approved_order_cannot_be_edited(self):
        order = self.order(self.buyer_a, status="APPROVED")
        self.login(self.buyer_a)
        response = self.client.get(self.url("procurement:order_edit", self.a, order.pk))
        self.assertEqual(response.status_code, 302)

    def test_a_draft_can_be_cancelled_but_an_approved_order_cannot(self):
        draft = self.order(self.buyer_a, number="PO-D")
        approved = self.order(self.buyer_a, status="APPROVED", number="PO-A")
        self.login(self.buyer_a)
        self.client.post(self.url("procurement:order_cancel", self.a, draft.pk))
        self.client.post(self.url("procurement:order_cancel", self.a, approved.pk))
        draft.refresh_from_db()
        approved.refresh_from_db()
        self.assertEqual(draft.status, "CANCELLED")
        self.assertEqual(approved.status, "APPROVED")

    def test_an_order_of_another_company_cannot_be_opened(self):
        other_user = self.make_employee(self.b, "buyer_b", self.proc_b, "STAFF")
        order = self.order(other_user, self.b)
        self.login(self.buyer_a)
        self.assertEqual(self.client.get(self.url("procurement:order_detail", self.a, order.pk)).status_code, 404)

    # ---- approval -------------------------------------------------------------------

    def test_head_of_procurement_approves_and_it_is_recorded(self):
        order = self.order(self.buyer_a)
        self.login(self.head_a)
        response = self.client.post(self.url("procurement:order_approve", self.a, order.pk))
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, "APPROVED")
        self.assertEqual(order.approved_by, self.head_a)
        self.assertIsNotNone(order.approved_at)

    def test_ordinary_staff_cannot_approve(self):
        order = self.order(self.head_a)
        self.login(self.buyer_a)
        response = self.client.post(self.url("procurement:order_approve", self.a, order.pk))
        self.assertEqual(response.status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, "DRAFT")

    def test_nobody_but_a_superuser_can_approve_their_own_order(self):
        order = self.order(self.head_a)
        self.login(self.head_a)
        self.client.post(self.url("procurement:order_approve", self.a, order.pk))
        order.refresh_from_db()
        self.assertEqual(order.status, "DRAFT")
        self.assertIsNone(order.approved_by)

    def test_a_superuser_can_approve(self):
        order = self.order(self.buyer_a)
        root = User.objects.create_superuser("root", password="x")
        self.login(root)
        self.client.post(self.url("procurement:order_approve", self.a, order.pk))
        order.refresh_from_db()
        self.assertEqual(order.status, "APPROVED")

    def test_an_order_cannot_be_approved_twice(self):
        order = self.order(self.buyer_a)
        self.login(self.head_a)
        url = self.url("procurement:order_approve", self.a, order.pk)
        self.client.post(url)
        order.refresh_from_db()
        first_time = order.approved_at
        self.client.post(url)
        order.refresh_from_db()
        self.assertEqual(order.approved_at, first_time)

    def test_the_head_of_another_company_cannot_approve(self):
        order = self.order(self.buyer_a)
        self.login(self.head_b)
        response = self.client.post(self.url("procurement:order_approve", self.b, order.pk))
        self.assertEqual(response.status_code, 404)
        order.refresh_from_db()
        self.assertEqual(order.status, "DRAFT")

    def test_approval_needs_a_post_request(self):
        order = self.order(self.buyer_a)
        self.login(self.head_a)
        response = self.client.get(self.url("procurement:order_approve", self.a, order.pk))
        self.assertEqual(response.status_code, 405)

    def test_an_order_without_lines_cannot_be_approved(self):
        order = self.order(self.buyer_a)
        order.lines.all().delete()
        self.login(self.head_a)
        self.client.post(self.url("procurement:order_approve", self.a, order.pk))
        order.refresh_from_db()
        self.assertEqual(order.status, "DRAFT")

    def test_the_detail_page_shows_the_approve_button_only_to_the_head(self):
        order = self.order(self.buyer_a)
        url = self.url("procurement:order_detail", self.a, order.pk)
        self.login(self.head_a)
        self.assertContains(self.client.get(url), "Approve Purchase Order")
        self.login(self.buyer_a)
        self.assertNotContains(self.client.get(url), "Approve Purchase Order")

    # ---- the rest of the chain -----------------------------------------------------

    def test_only_an_approved_order_is_offered_to_quality_control(self):
        draft = self.order(self.buyer_a, number="PO-D")
        approved = self.order(self.buyer_a, status="APPROVED", number="PO-A")
        queryset = QualityInspectionForm(company=self.a["company"]).fields["purchase_order_line"].queryset
        orders = set(queryset.values_list("purchase_order__order_number", flat=True))
        self.assertEqual(orders, {"PO-A"})

    def test_dashboard_links_to_procurement_only_for_permitted_staff(self):
        link = self.url("procurement:order_list", self.a)
        self.login(self.buyer_a)
        self.assertContains(self.client.get(reverse("dashboard")), link)
        self.login(self.store_a)
        self.assertNotContains(self.client.get(reverse("dashboard")), link)
