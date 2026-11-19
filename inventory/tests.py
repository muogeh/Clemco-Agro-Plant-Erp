from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from core.models import Company, Site, Warehouse, Department, Role, EmployeeProfile
from .models import ProductCategory, Product, StockBalance, StockMovement
from .services import receive_stock, issue_stock, transfer_stock


User = get_user_model()


class InventoryServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="inventorytester",
            password="TestPassword123!",
        )

        self.company = Company.objects.create(
            name="Test Agro Company",
        )

        self.site = Site.objects.create(
            company=self.company,
            name="Test Factory",
            code="TEST-FAC",
            site_type="FACTORY",
            city="Otukpo",
            state="Benue",
            country="Nigeria",
        )

        self.warehouse_one = Warehouse.objects.create(
            site=self.site,
            name="Main Warehouse",
            code="MAIN",
        )

        self.warehouse_two = Warehouse.objects.create(
            site=self.site,
            name="Production Warehouse",
            code="PROD",
        )

        self.category = ProductCategory.objects.create(
            company=self.company,
            name="Raw Materials",
            code="RAW",
        )

        self.product = Product.objects.create(
            company=self.company,
            category=self.category,
            code="SOY001",
            name="Soyabeans",
            unit="KG",
            reorder_level=Decimal("100"),
        )

        inventory_department = Department.objects.create(
            company=self.company, name="Inventory", code="INVENTORY",
        )
        warehouse_role = Role.objects.create(
            company=self.company, code="WAREHOUSE_OFFICER", name="Warehouse Officer",
        )
        EmployeeProfile.objects.create(
            user=self.user, company=self.company, site=self.site,
            department=inventory_department, role=warehouse_role,
            employee_number="E-INV-TESTER", job_title="Warehouse Officer",
        )

    def test_receive_stock(self):
        receive_stock(
            self.product,
            self.warehouse_one,
            "500",
            "1200",
            "REC-001",
            self.user,
        )

        balance = StockBalance.objects.get(
            product=self.product,
            warehouse=self.warehouse_one,
        )

        self.assertEqual(balance.quantity, Decimal("500"))
        self.assertEqual(
            StockMovement.objects.filter(
                movement_type="RECEIPT"
            ).count(),
            1,
        )

    def test_issue_stock(self):
        receive_stock(
            self.product,
            self.warehouse_one,
            "500",
            "1200",
            "REC-002",
            self.user,
        )

        issue_stock(
            self.product,
            self.warehouse_one,
            "100",
            "1200",
            "ISS-001",
            self.user,
        )

        balance = StockBalance.objects.get(
            product=self.product,
            warehouse=self.warehouse_one,
        )

        self.assertEqual(balance.quantity, Decimal("400"))

    def test_cannot_issue_more_than_available(self):
        receive_stock(
            self.product,
            self.warehouse_one,
            "100",
            "1200",
            "REC-003",
            self.user,
        )

        with self.assertRaises(ValidationError):
            issue_stock(
                self.product,
                self.warehouse_one,
                "200",
                "1200",
                "ISS-002",
                self.user,
            )

        balance = StockBalance.objects.get(
            product=self.product,
            warehouse=self.warehouse_one,
        )

        self.assertEqual(balance.quantity, Decimal("100"))

    def test_transfer_stock(self):
        receive_stock(
            self.product,
            self.warehouse_one,
            "500",
            "1200",
            "REC-004",
            self.user,
        )

        transfer_stock(
            self.product,
            self.warehouse_one,
            self.warehouse_two,
            "150",
            "TRF-001",
            self.user,
        )

        source = StockBalance.objects.get(
            product=self.product,
            warehouse=self.warehouse_one,
        )

        destination = StockBalance.objects.get(
            product=self.product,
            warehouse=self.warehouse_two,
        )

        self.assertEqual(source.quantity, Decimal("350"))
        self.assertEqual(destination.quantity, Decimal("150"))

    def test_cannot_transfer_to_same_warehouse(self):
        with self.assertRaises(ValidationError):
            transfer_stock(
                self.product,
                self.warehouse_one,
                self.warehouse_one,
                "10",
                "TRF-002",
                self.user,
            )

    def test_invalid_quantity_is_rejected(self):
        with self.assertRaises(ValidationError):
            receive_stock(
                self.product,
                self.warehouse_one,
                "0",
                "1200",
                "REC-005",
                self.user,
            )