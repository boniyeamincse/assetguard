#!/bin/bash
set -euo pipefail

PG_DATA="/var/lib/postgresql/data"
PG_BIN="/usr/lib/postgresql/15/bin"
PG_OPTIONS="-c listen_addresses=localhost -c hba_file=/etc/assetguard/pg_hba.conf"
SECRET_FILE="/data/secret_key"
PASSWORD_FILE="/data/db_password"

# --- Configuration: values passed with `docker run -e` always win ---
# Generated once and kept, readable by root only.
generated() {
    if [ ! -s "$1" ]; then
        (umask 077; python -c "import secrets; print(secrets.token_urlsafe(50))" > "$1")
    fi
    cat "$1"
}
OWN_DATABASE=false
if [ -z "${DATABASE_URL:-}" ]; then
    OWN_DATABASE=true
    DATABASE_PASSWORD="$(generated "$PASSWORD_FILE")"
    DATABASE_URL="postgres://assetguard:$DATABASE_PASSWORD@127.0.0.1:5432/assetguard"
fi
export DATABASE_URL
export ALLOWED_HOSTS="${ALLOWED_HOSTS:-*}"

mkdir -p "$MEDIA_ROOT"
chown -R assetguard:assetguard "$MEDIA_ROOT"
chmod 0750 "$MEDIA_ROOT"  # not for the user that runs scanning tools

if [ -z "${SECRET_KEY:-}" ]; then
    SECRET_KEY="$(generated "$SECRET_FILE")"  # kept, so sessions survive a restart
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

su - postgres -c "$PG_BIN/pg_ctl -D $PG_DATA -o '$PG_OPTIONS' -l /tmp/pg_startup.log -w start"

if [ "$FIRST_RUN" = true ]; then
    echo "Creating assetguard user and database..."
    su - postgres -c "psql -v ON_ERROR_STOP=1 -c \"CREATE USER assetguard;\""
    su - postgres -c "psql -v ON_ERROR_STOP=1 -c \"CREATE DATABASE assetguard OWNER assetguard;\""
fi

if [ "$OWN_DATABASE" = true ]; then
    # At every start, so that databases from before this password get it too. On standard input, not in the arguments.
    echo "ALTER USER assetguard WITH PASSWORD '$DATABASE_PASSWORD';" | su - postgres -c "psql -q -v ON_ERROR_STOP=1"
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
