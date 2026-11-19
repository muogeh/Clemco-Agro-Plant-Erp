from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import (
    Company,
    Site,
    Department,
    Warehouse,
    EmployeeProfile,
    Role,
)

from .access import (
    has_erp_access,
    can_access_department,
    can_manage_employee,
    get_role_code,
)


User = get_user_model()


class CompanyStructureTests(TestCase):

    def setUp(self):
        self.company = Company.objects.create(
            name="Clemco Agro-Plant Limited",
            country="Nigeria",
            currency="NGN",
        )

        self.site = Site.objects.create(
            company=self.company,
            name="Otukpo Factory",
            code="OTK-FAC-001",
            site_type=Site.SiteType.FACTORY,
            city="Otukpo",
            state="Benue",
        )

        self.department = Department.objects.create(
            company=self.company,
            name="Inventory and Warehouse",
            code="INV",
        )

    def test_company_creation(self):
        self.assertEqual(
            self.company.name,
            "Clemco Agro-Plant Limited"
        )

    def test_site_belongs_to_company(self):
        self.assertEqual(
            self.site.company,
            self.company
        )

    def test_department_belongs_to_company(self):
        self.assertEqual(
            self.department.company,
            self.company
        )

    def test_warehouse_creation(self):
        warehouse = Warehouse.objects.create(
            site=self.site,
            name="Raw Materials Warehouse",
            code="RAW-001",
        )

        self.assertEqual(
            warehouse.site,
            self.site
        )

    def test_employee_profile_connects_to_existing_user(self):
        user = User.objects.create_user(
            username="employee001",
            password="TestPassword123!"
        )

        employee = EmployeeProfile.objects.create(
            user=user,
            company=self.company,
            site=self.site,
            department=self.department,
            employee_number="CLM-0001",
            job_title="Store Officer",
        )

        self.assertEqual(
            employee.user.username,
            "employee001"
        )

        self.assertEqual(
            user.employee_profile,
            employee
        )

    def test_employee_cannot_use_site_from_another_company(self):
        another_company = Company.objects.create(
            name="Another Company"
        )

        another_site = Site.objects.create(
            company=another_company,
            name="Other Factory",
            code="OTH-001",
        )

        user = User.objects.create_user(
            username="employee002",
            password="TestPassword123!"
        )

        employee = EmployeeProfile(
            user=user,
            company=self.company,
            site=another_site,
            department=self.department,
            employee_number="CLM-0002",
            job_title="Production Officer",
        )

        with self.assertRaises(ValidationError):
            employee.full_clean()

    def test_employee_cannot_use_department_from_another_company(self):
        another_company = Company.objects.create(
            name="Third Company"
        )

        another_department = Department.objects.create(
            company=another_company,
            name="Other Department",
            code="OTH-DEPT",
        )

        user = User.objects.create_user(
            username="employee003",
            password="TestPassword123!"
        )

        employee = EmployeeProfile(
            user=user,
            company=self.company,
            site=self.site,
            department=another_department,
            employee_number="CLM-0003",
            job_title="Officer",
        )

        with self.assertRaises(ValidationError):
            employee.full_clean()

    def test_duplicate_employee_number_is_rejected(self):
        first_user = User.objects.create_user(
            username="employee004",
            password="TestPassword123!"
        )

        second_user = User.objects.create_user(
            username="employee005",
            password="TestPassword123!"
        )

        EmployeeProfile.objects.create(
            user=first_user,
            company=self.company,
            site=self.site,
            department=self.department,
            employee_number="CLM-0004",
            job_title="Store Officer",
        )

        duplicate = EmployeeProfile(
            user=second_user,
            company=self.company,
            site=self.site,
            department=self.department,
            employee_number="CLM-0004",
            job_title="Account Officer",
        )

        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_duplicate_site_code_is_rejected(self):
        duplicate = Site(
            company=self.company,
            name="Second Otukpo Factory",
            code="OTK-FAC-001",
        )

        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_duplicate_warehouse_code_is_rejected(self):
        Warehouse.objects.create(
            site=self.site,
            name="Raw Materials Warehouse",
            code="WH-001",
        )

        duplicate = Warehouse(
            site=self.site,
            name="Finished Goods Warehouse",
            code="WH-001",
        )

        with self.assertRaises(ValidationError):
            duplicate.full_clean()


class EmployeeAccessTests(TestCase):

    def setUp(self):
        self.company = Company.objects.create(
            name="Access Test Company"
        )

        self.site = Site.objects.create(
            company=self.company,
            name="Test Factory",
            code="TEST-FAC-001",
        )

        self.department = Department.objects.create(
            company=self.company,
            name="Production",
            code="PRODUCTION",
        )

        self.other_department = Department.objects.create(
            company=self.company,
            name="Finance",
            code="FINANCE",
        )

        self.manager_role = Role.objects.create(
            company=self.company,
            name="Department Manager",
            code="DEPARTMENT_MANAGER",
        )

        self.staff_role = Role.objects.create(
            company=self.company,
            name="Staff",
            code="STAFF",
        )

        self.auditor_role = Role.objects.create(
            company=self.company,
            name="Internal Auditor",
            code="INTERNAL_AUDITOR",
        )

        self.manager_user = User.objects.create_user(
            username="production_manager",
            password="TestPassword123!"
        )

        self.manager = EmployeeProfile.objects.create(
            user=self.manager_user,
            company=self.company,
            site=self.site,
            department=self.department,
            role=self.manager_role,
            employee_number="EMP001",
            job_title="Production Manager",
        )

        self.staff_user = User.objects.create_user(
            username="production_staff",
            password="TestPassword123!"
        )

        self.staff = EmployeeProfile.objects.create(
            user=self.staff_user,
            company=self.company,
            site=self.site,
            department=self.department,
            role=self.staff_role,
            employee_number="EMP002",
            job_title="Production Officer",
        )

        self.auditor_user = User.objects.create_user(
            username="internal_auditor",
            password="TestPassword123!"
        )

        self.auditor = EmployeeProfile.objects.create(
            user=self.auditor_user,
            company=self.company,
            site=self.site,
            department=self.other_department,
            role=self.auditor_role,
            employee_number="EMP003",
            job_title="Internal Auditor",
        )

    def test_active_employee_has_erp_access(self):
        self.assertTrue(
            has_erp_access(self.manager_user)
        )

    def test_employee_without_profile_has_no_erp_access(self):
        user = User.objects.create_user(
            username="unassigned",
            password="TestPassword123!"
        )

        self.assertFalse(
            has_erp_access(user)
        )

    def test_manager_can_access_own_department(self):
        self.assertTrue(
            can_access_department(
                self.manager_user,
                self.department
            )
        )

    def test_manager_cannot_access_another_department(self):
        self.assertFalse(
            can_access_department(
                self.manager_user,
                self.other_department
            )
        )

    def test_staff_can_read_own_department(self):
        self.assertTrue(
            can_access_department(
                self.staff_user,
                self.department,
                write=False
            )
        )

    def test_staff_cannot_manage_another_employee(self):
        self.assertFalse(
            can_manage_employee(
                self.staff_user,
                self.manager
            )
        )

    def test_department_manager_can_manage_employee_in_own_department(self):
        self.assertTrue(
            can_manage_employee(
                self.manager_user,
                self.staff
            )
        )

    def test_auditor_can_read_other_department(self):
        self.assertTrue(
            can_access_department(
                self.auditor_user,
                self.department,
                write=False
            )
        )

    def test_auditor_cannot_write_to_other_department(self):
        self.assertFalse(
            can_access_department(
                self.auditor_user,
                self.department,
                write=True
            )
        )

    def test_get_role_code(self):
        self.assertEqual(
            get_role_code(self.manager_user),
            "DEPARTMENT_MANAGER"
        )