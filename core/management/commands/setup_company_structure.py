from django.core.management.base import BaseCommand, CommandError

from core.models import Company, Department


STANDARD_DEPARTMENTS = [
    {
        "code": "MGMT",
        "name": "Management",
        "description": "Executive management and strategic direction.",
    },
    {
        "code": "ADMIN_HR",
        "name": "Administration and Human Resources",
        "description": "Administration, employee records and HR operations.",
    },
    {
        "code": "PROC_LOG",
        "name": "Procurement and Logistics",
        "description": "Purchasing, suppliers, transport and logistics.",
    },
    {
        "code": "INVENTORY",
        "name": "Inventory and Warehouse",
        "description": "Stock control, storage and warehouse operations.",
    },
    {
        "code": "WEIGHBRIDGE",
        "name": "Weighbridge",
        "description": "Vehicle weighing and weight records.",
    },
    {
        "code": "QUALITY",
        "name": "Quality Control and Laboratory",
        "description": "Inspection, sampling and laboratory analysis.",
    },
    {
        "code": "PRODUCTION",
        "name": "Production and Operations",
        "description": "Factory processing and production operations.",
    },
    {
        "code": "SALES",
        "name": "Sales and Marketing",
        "description": "Sales, customers and marketing activities.",
    },
    {
        "code": "FINANCE",
        "name": "Finance and Accounting",
        "description": "Accounting, payments, budgets and financial reporting.",
    },
    {
        "code": "EHS",
        "name": "Environmental Health and Safety",
        "description": "Environmental, health and workplace safety.",
    },
    {
        "code": "AUDIT",
        "name": "Internal Audit",
        "description": "Independent review and internal controls.",
    },
]


class Command(BaseCommand):
    help = "Create the standard departments for an existing company."

    def add_arguments(self, parser):
        parser.add_argument(
            "--company",
            required=True,
            help="Exact name of the existing company.",
        )

    def handle(self, *args, **options):
        company_name = options["company"]

        try:
            company = Company.objects.get(
                name=company_name,
                is_active=True,
            )
        except Company.DoesNotExist:
            raise CommandError(
                f"Active company '{company_name}' was not found."
            )
        except Company.MultipleObjectsReturned:
            raise CommandError(
                "More than one company matched. Check company records."
            )

        created_count = 0
        existing_count = 0

        for item in STANDARD_DEPARTMENTS:
            department, created = Department.objects.get_or_create(
                company=company,
                code=item["code"],
                defaults={
                    "name": item["name"],
                    "description": item["description"],
                    "is_active": True,
                },
            )

            if created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created: {department.name}"
                    )
                )
            else:
                existing_count += 1
                self.stdout.write(
                    f"Already exists: {department.name}"
                )

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"Department setup completed for {company.name}."
            )
        )
        self.stdout.write(f"New departments: {created_count}")
        self.stdout.write(f"Existing departments: {existing_count}")