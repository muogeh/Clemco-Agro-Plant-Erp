# Agro-Plant ERP

A Django-based ERP project modelled on an agro-processing factory. It covers inventory,
procurement, goods receiving, quality control and weighbridge operations, with role-based
access, approval rules and an audit trail for stock movements.

**Tech stack:** Python 3.12, Django, SQLite, Django test runner

**Apps:** core, inventory, procurement, quality, weighbridge, receiving

## Features

- Inventory with stock movements and an audit trail
- Procurement: suppliers, purchase orders with automatic numbers, and approval by the head of Procurement (no self-approval)
- Quality Control inspections that must be completed before material is received
- Weighbridge tickets with automatic net weight (gross minus tare)
- Goods receiving linked to purchase orders, QC results and stock
- Role-based access by department and company

## Setup (Ubuntu, Python 3.12)

```bash
cd agroplant_erp
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 manage.py migrate
python3 manage.py createsuperuser
```

Create a sample company and its structure (the company name must match exactly):

```bash
python3 manage.py shell -c "from core.models import Company; Company.objects.get_or_create(name='Sample Agro-Plant Ltd')"
python3 manage.py setup_company_structure --company "Sample Agro-Plant Ltd"
python3 manage.py setup_company_roles --company "Sample Agro-Plant Ltd"
```

Start the server and log in at http://127.0.0.1:8000/login/ :

```bash
python3 manage.py runserver
```

Register employees at /employees/register/ after logging in. Employees need an
employee profile (company, site, department, role) to use the department pages.

`setup_dev.sh` rebuilds the development environment, and `backup_db.py` backs up the database.

## Pages

- /login/, /dashboard/, /employees/, /organisational-chart/
- /inventory/?company=1
- /receiving/?company=1 (goods receipts)
- /quality/?company=1 (quality inspections)
- Weighbridge and procurement pages: [add the URLs]

A superuser must add ?company=<id>. Other users use their own company automatically.

## Tests

```bash
python3 manage.py check
python3 manage.py makemigrations --check --dry-run
python3 manage.py test
```

All tests pass. [Replace with the number from your latest run]

## Access rules

- Inventory pages need the INVENTORY department, quality pages need QUALITY.
- Department staff with an operational role (Warehouse Officer, QC Officer,
  Weighbridge Officer, Supervisor, Staff, Finance Manager) can record in their own
  department. Department Managers can do everything in their own department.
- Managing Director, System Administrator, Internal Auditor and HR Manager can view
  but not post. Superusers have full access.
- Users cannot act on another company's records.

## Workflow rules

1. Quality Control inspects first and records Accepted, Rejected or Partially Accepted.
   Only approved or partly received purchase orders can be inspected.
   A decided inspection is final.
2. The weighbridge records a ticket only for accepted or partly accepted material.
   Net weight is gross minus tare.
3. The warehouse records a goods receipt (draft). A draft never changes stock.
4. Confirming a receipt adds stock once, converts KG to TON where needed, cannot
   exceed the net weight, the QC accepted quantity or the purchase order total,
   and writes a stock movement with an audit trail.
5. Rejected material never enters inventory.

## Roadmap

- Spec-driven raw material limits (moisture, oil, foreign material, damaged, mouldy, insects)
- Finished goods lab module with colour measurement
- Requisition and approval engine
- Finance documentation step

## Note

This is a portfolio project using sample data and development settings only
(DEBUG = True, empty ALLOWED_HOSTS, fixed SECRET_KEY). It is not intended for production use.
`recovery_backup/` keeps files moved out during cleanup.
