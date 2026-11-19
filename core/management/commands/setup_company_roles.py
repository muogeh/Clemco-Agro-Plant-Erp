from django.core.management.base import BaseCommand, CommandError

from core.models import Company, Role


STANDARD_ROLES = [
    {
        "code": "SYSTEM_ADMIN",
        "name": "System Administrator",
        "description": "Responsible for authorised system administration.",
    },
    {
        "code": "MANAGING_DIRECTOR",
        "name": "Managing Director",
        "description": "Provides overall company leadership and oversight.",
    },
    {
        "code": "DEPARTMENT_MANAGER",
        "name": "Department Manager",
        "description": "Manages an assigned department.",
    },
    {
        "code": "SUPERVISOR",
        "name": "Supervisor",
        "description": "Supervises authorised departmental activities.",
    },
    {
        "code": "STAFF",
        "name": "Staff",
        "description": "Performs assigned staff duties.",
    },
    {
        "code": "FINANCE_MANAGER",
        "name": "Finance Manager",
        "description": "Manages authorised finance and accounting activities.",
    },
    {
    "code": "HR_MANAGER",
    "name": "HR Manager",
    "description": "Manages authorised employee records and human resources activities.",
    },
    {
        "code": "INTERNAL_AUDITOR",
        "name": "Internal Auditor",
        "description": "Reviews company records and internal controls.",
    },
    {
        "code": "WAREHOUSE_OFFICER",
        "name": "Warehouse Officer",
        "description": "Handles authorised warehouse activities.",
    },
    {
        "code": "QC_OFFICER",
        "name": "QC Officer",
        "description": "Handles quality control and laboratory activities.",
    },
    {
        "code": "WEIGHBRIDGE_OFFICER",
        "name": "Weighbridge Officer",
        "description": "Handles authorised weighbridge activities.",
    },
]


class Command(BaseCommand):
    help = "Create standard roles for an existing company."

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
                "More than one matching company was found."
            )

        created_count = 0
        existing_count = 0

        for item in STANDARD_ROLES:
            role, created = Role.objects.get_or_create(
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
                    self.style.SUCCESS(f"Created: {role.name}")
                )
            else:
                existing_count += 1
                self.stdout.write(
                    f"Already exists: {role.name}"
                )

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"Role setup completed for {company.name}."
            )
        )
        self.stdout.write(f"New roles: {created_count}")
        self.stdout.write(f"Existing roles: {existing_count}")