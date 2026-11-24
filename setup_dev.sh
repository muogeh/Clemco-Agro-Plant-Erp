#!/usr/bin/env bash
# Rebuilds the development environment on a fresh or wiped computer.
#
# Usage, from inside the project folder:
#   bash setup_dev.sh                           # new empty database with company setup
#   bash setup_dev.sh backups/db_XXXX.sqlite3   # start from a saved database backup
set -e

if [ ! -f manage.py ]; then
    echo "Run this from the project folder (manage.py must be here)."
    exit 1
fi

python3 -m venv venv
source venv/bin/activate
pip install -q -r requirements.txt

if [ -n "$1" ]; then
    if [ -f db.sqlite3 ]; then
        echo "db.sqlite3 already exists. Move it away first. Nothing was overwritten."
        exit 1
    fi
    if [ ! -f "$1" ]; then
        echo "Backup file not found: $1"
        exit 1
    fi
    cp "$1" db.sqlite3
    echo "Database restored from $1"
fi

python3 manage.py migrate

python3 manage.py shell -c "from core.models import Company, Site; c, _ = Company.objects.get_or_create(name='Clemco Agro-Plant Limited'); Site.objects.get_or_create(company=c, code='OTUKPO', defaults={'name': 'Otukpo Factory', 'site_type': 'FACTORY', 'city': 'Otukpo', 'state': 'Benue', 'country': 'Nigeria'})"
python3 manage.py setup_company_structure --company "Clemco Agro-Plant Limited"
python3 manage.py setup_company_roles --company "Clemco Agro-Plant Limited"
python3 manage.py check

HAS_ADMIN=$(python3 manage.py shell -c "from django.contrib.auth.models import User; print(User.objects.filter(is_superuser=True).exists())" | tail -1)
echo
echo "Setup finished."
if [ "$HAS_ADMIN" != "True" ]; then
    echo "Create your administrator account now:  python3 manage.py createsuperuser"
fi
echo "Start the server with:  source venv/bin/activate  then  python3 manage.py runserver"
