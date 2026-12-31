#!/bin/bash
set -euo pipefail

PG_DATA="/var/lib/postgresql/data"
PG_BIN="/usr/lib/postgresql/15/bin"
SECRET_FILE="/data/secret_key"

# --- Configuration: values passed with `docker run -e` always win ---
export DATABASE_URL="${DATABASE_URL:-postgres://assetguard:assetguard@127.0.0.1:5432/assetguard}"
export ALLOWED_HOSTS="${ALLOWED_HOSTS:-*}"

mkdir -p "$MEDIA_ROOT"
chown -R assetguard:assetguard "$MEDIA_ROOT"

if [ -z "${SECRET_KEY:-}" ]; then
    # Generate once and keep it, so sessions survive a restart.
    if [ ! -s "$SECRET_FILE" ]; then
        (umask 077; python -c "import secrets; print(secrets.token_urlsafe(50))" > "$SECRET_FILE")
    fi
    SECRET_KEY="$(cat "$SECRET_FILE")"
fi
export SECRET_KEY

# `docker exec <container> entrypoint.sh manage <command>` runs a command with the settings above.
if [ "${1:-}" = manage ]; then
    shift
    exec setpriv --reuid=assetguard --regid=assetguard --init-groups python manage.py "$@"
fi

# --- Database ---
chown postgres:postgres "$PG_DATA"
FIRST_RUN=false
if [ -z "$(ls -A "$PG_DATA")" ]; then
    FIRST_RUN=true
    echo "Initializing PostgreSQL database..."
    su - postgres -c "$PG_BIN/initdb -D $PG_DATA"
fi

su - postgres -c "$PG_BIN/pg_ctl -D $PG_DATA -o '-c listen_addresses=localhost' -l /tmp/pg_startup.log -w start"

if [ "$FIRST_RUN" = true ]; then
    echo "Creating assetguard user and database..."
    su - postgres -c "psql -v ON_ERROR_STOP=1 -c \"CREATE USER assetguard WITH PASSWORD 'assetguard';\""
    su - postgres -c "psql -v ON_ERROR_STOP=1 -c \"CREATE DATABASE assetguard OWNER assetguard;\""
fi

echo "Running Django migrations..."
python manage.py migrate --noinput

# --- First administrator: only when the database has no superuser yet ---
python manage.py shell <<'PY'
import os
import secrets
from django.contrib.auth import get_user_model

User = get_user_model()
username = os.environ.get('ADMIN_USERNAME') or 'admin'
if not User.objects.filter(is_superuser=True).exists() and not User.objects.filter(username=username).exists():
    supplied = os.environ.get('ADMIN_PASSWORD')
    password = supplied or secrets.token_urlsafe(12)
    email = os.environ.get('ADMIN_EMAIL') or 'admin@assetguard.local'
    User.objects.create_superuser(username, email, password, must_change_password=not supplied)
    shown = '(from ADMIN_PASSWORD)' if supplied else password
    print(f'Created administrator: username={username} password={shown}', flush=True)
PY
unset ADMIN_PASSWORD

su - postgres -c "$PG_BIN/pg_ctl -D $PG_DATA -m fast -w stop"

echo "Starting Supervisor..."
exec /usr/bin/supervisord -n -c /etc/supervisor/conf.d/supervisord.conf
