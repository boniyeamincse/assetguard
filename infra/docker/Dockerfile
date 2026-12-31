FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.production \
    MEDIA_ROOT=/data/media \
    SCANNER_TOOLS_DIR=/opt/assetguard/tools \
    SCANNER_TOOLS_USER=assetguard-tools

# PostgreSQL 15 (from the official PostgreSQL repository) and Supervisor
RUN apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates curl gnupg lsb-release netcat-traditional supervisor && \
    mkdir -p /etc/apt/keyrings && \
    curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc | gpg --dearmor -o /etc/apt/keyrings/postgresql.gpg && \
    echo "deb [signed-by=/etc/apt/keyrings/postgresql.gpg] http://apt.postgresql.org/pub/repos/apt/ $(lsb_release -cs)-pgdg main" > /etc/apt/sources.list.d/pgdg.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends postgresql-15 && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements/ requirements/
RUN pip install -r requirements/production.txt

# The scanning tools, checked against the SHA-256 in versions.toml. Only those that a stage uses.
COPY backend/scripts/install_tools.py scripts/
COPY backend/scanner/tools/versions.toml scanner/tools/
RUN python scripts/install_tools.py naabu

COPY LICENSE THIRD_PARTY_NOTICES.md ./
COPY backend/ ./
COPY infra/docker/entrypoint.sh /usr/local/bin/entrypoint.sh
COPY infra/docker/pg_hba.conf /etc/assetguard/pg_hba.conf

# The web process runs as an unprivileged user that owns only /data.
# Scanning tools run as a third user, who can read neither /data nor the settings of the other processes.
RUN useradd --system --no-create-home --shell /usr/sbin/nologin assetguard && \
    useradd --system --no-create-home --shell /usr/sbin/nologin assetguard-tools && \
    mkdir -p /data/media /var/lib/postgresql/data /var/run/postgresql /var/log/supervisor && \
    chown -R assetguard:assetguard /data && \
    chown -R postgres:postgres /var/lib/postgresql /var/run/postgresql && \
    SECRET_KEY=build-only DATABASE_URL=postgres://unused python manage.py collectstatic --noinput && \
    chmod +x /usr/local/bin/entrypoint.sh

COPY infra/docker/supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Database files; uploads and the generated secret key.
VOLUME ["/var/lib/postgresql/data", "/data"]

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD nc -z 127.0.0.1 8001

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
