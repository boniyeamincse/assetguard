#!/bin/bash
set -e

PG_DATA="/var/lib/postgresql/data"

# Initialize PostgreSQL if the data directory is empty
if [ -z "$(ls -A $PG_DATA)" ]; then
    echo "Initializing PostgreSQL database..."
    su - postgres -c "/usr/lib/postgresql/15/bin/initdb -D $PG_DATA"
    
    # Start PostgreSQL temporarily to create DB and user
    su - postgres -c "/usr/lib/postgresql/15/bin/pg_ctl -D $PG_DATA -o '-c listen_addresses=localhost' -w start"
    
    echo "Creating assetguard user and database..."
    su - postgres -c "psql -c \"CREATE USER assetguard WITH PASSWORD 'assetguard';\"" || true
    su - postgres -c "psql -c \"CREATE DATABASE assetguard OWNER assetguard;\"" || true
    su - postgres -c "psql -c \"ALTER ROLE assetguard SET client_encoding TO 'utf8';\"" || true
    su - postgres -c "psql -c \"ALTER ROLE assetguard SET default_transaction_isolation TO 'read committed';\"" || true
    su - postgres -c "psql -c \"ALTER ROLE assetguard SET timezone TO 'UTC';\"" || true
else
    # Start PostgreSQL temporarily for migrations if already initialized
    su - postgres -c "/usr/lib/postgresql/15/bin/pg_ctl -D $PG_DATA -o '-c listen_addresses=localhost' -w start"
fi

# Make sure Postgres is up
echo "Waiting for PostgreSQL..."
while ! nc -z localhost 5432; do
  sleep 0.5
done
echo "PostgreSQL started."

echo "Running Django migrations..."
export DATABASE_URL="postgres://assetguard:assetguard@127.0.0.1:5432/assetguard"
export DEBUG="False"
export ALLOWED_HOSTS="*"
export SECRET_KEY="django-insecure-replace-this-in-production"
python manage.py migrate --noinput

echo "Collecting static files..."
python manage.py collectstatic --noinput

echo "Setting up default admin account..."
python -c "
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@assetguard.local', 'admin123')
" || true

# Stop temporary PostgreSQL process
echo "Stopping temporary PostgreSQL..."
su - postgres -c "/usr/lib/postgresql/15/bin/pg_ctl -D $PG_DATA -m fast -w stop"

# Start Supervisor to run both Postgres and Gunicorn
echo "Starting Supervisor..."
exec /usr/bin/supervisord -n -c /etc/supervisor/conf.d/supervisord.conf
