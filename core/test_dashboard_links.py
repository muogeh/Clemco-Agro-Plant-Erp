from django.contrib.auth.models import User
from django.urls import reverse

from core.models import Department
from receiving.test_workflow import ReceivingTestBase


class DashboardModuleLinkTests(ReceivingTestBase):
    """The dashboard opens the modules that exist, for the people allowed to use them."""

    def setUp(self):
        self.ctx = self.make_company("A")
        self.company_id = self.ctx["company"].pk
        self.quality_dept = Department.objects.create(
            company=self.ctx["company"], name="Quality", code="QUALITY"
        )
        self.finance_dept = Department.objects.create(
            company=self.ctx["company"], name="Finance", code="FINANCE"
        )
        self.mgmt_dept = Department.objects.create(
            company=self.ctx["company"], name="Management", code="MGMT"
        )

    def dashboard(self, user):
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        return response

    def inventory_url(self):
        return f"{reverse('inventory:dashboard')}?company={self.company_id}"

    def receiving_url(self):
        return f"{reverse('receiving:goods_receipt_list')}?company={self.company_id}"

    def quality_url(self):
        return f"{reverse('quality:inspection_list')}?company={self.company_id}"

    def test_superuser_sees_all_built_module_links(self):
        root = User.objects.create_superuser("root", password="x")
        response = self.dashboard(root)
        self.assertContains(response, self.inventory_url())
        self.assertContains(response, self.receiving_url())
        self.assertContains(response, self.quality_url())

    def test_inventory_officer_sees_inventory_and_receiving_only(self):
        user = self.make_employee(self.ctx, "store1", self.ctx["dept"], "WAREHOUSE_OFFICER")
        response = self.dashboard(user)
        self.assertContains(response, self.inventory_url())
        self.assertContains(response, self.receiving_url())
        self.assertNotContains(response, self.quality_url())

    def test_qc_officer_sees_quality_only(self):
        user = self.make_employee(self.ctx, "qc1", self.quality_dept, "QC_OFFICER")
        response = self.dashboard(user)
        self.assertContains(response, self.quality_url())
        self.assertNotContains(response, self.inventory_url())
        self.assertNotContains(response, self.receiving_url())

    def test_finance_employee_sees_no_module_links(self):
        user = self.make_employee(self.ctx, "fin1", self.finance_dept, "FINANCE_MANAGER")
        response = self.dashboard(user)
        self.assertNotContains(response, self.inventory_url())
        self.assertNotContains(response, self.receiving_url())
        self.assertNotContains(response, self.quality_url())

    def test_managing_director_can_open_the_modules_to_view(self):
        user = self.make_employee(self.ctx, "md1", self.mgmt_dept, "MANAGING_DIRECTOR")
        response = self.dashboard(user)
        self.assertContains(response, self.inventory_url())
        self.assertContains(response, self.quality_url())

    def test_dashboard_still_opens_when_no_company_exists(self):
        from core.models import Company
        Company.objects.all().update(is_active=False)
        root = User.objects.create_superuser("root", password="x")
        response = self.dashboard(root)
        self.assertNotContains(response, "?company=")
