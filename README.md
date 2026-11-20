# Clemco Agro-Plant Limited

Company management system for Clemco Agro-Plant Limited, Otukpo, Benue State, Nigeria.
Apps: core, inventory, procurement, quality, weighbridge, receiving.

## Setup (Ubuntu, Python 3.12)

```
cd agroplant_erp
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 manage.py migrate
python3 manage.py createsuperuser
```

Create the company and its structure (the company name must match exactly):

```
python3 manage.py shell -c "from core.models import Company; Company.objects.get_or_create(name='Clemco Agro-Plant Limited')"
python3 manage.py setup_company_structure --company "Clemco Agro-Plant Limited"
python3 manage.py setup_company_roles --company "Clemco Agro-Plant Limited"
```

Then start the server and log in at http://127.0.0.1:8000/login/ :

```
python3 manage.py runserver
```

Register employees at /employees/register/ after logging in. Employees need an
employee profile (company, site, department, role) to use the department pages.

## Pages

- /login/, /dashboard/, /employees/, /organisational-chart/
- /inventory/?company=1
- /receiving/?company=1  (goods receipts)
- /quality/?company=1    (quality inspections)

A superuser must add ?company=<id>. Other users use their own company automatically.

## Tests

```
python3 manage.py check
python3 manage.py makemigrations --check --dry-run
python3 manage.py test core inventory procurement quality weighbridge receiving
```

Expected: 92 tests, all passing.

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

## Known limits and next steps

- No web pages yet for weighbridge and procurement; no finance documentation step.
- Dashboard sidebar links do not yet open the module pages.
- Planned: spec-driven raw material limits (moisture, oil, foreign material,
  damaged, mouldy, insects), finished goods lab module with Lovibond colour,
  requisition and approval engine.
- Development settings only: DEBUG = True, empty ALLOWED_HOSTS, fixed SECRET_KEY.
- `recovery_backup/` keeps the files that were moved out during cleanup.
