# Deployment & Troubleshooting

## Configuration

Settings come from environment variables, or from `backend/.env` (see `backend/.env.example`). Run the commands on this page from `backend/`.

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | see below | Environment variable only, not read from `.env`. |
| `SECRET_KEY` | none | Required in production. The Docker image generates and stores one if unset. |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names. The Docker image defaults to `*`; set your real host in production. |
| `DATABASE_URL` | the `make db-up` database in development | Required in production: `postgres://user:pass@host:5432/name`. Use PostgreSQL 15 or later. The Docker image has its own database and generates the password; leave it unset there unless you use another server. |
| `MEDIA_ROOT` | `./media` | Upload directory. `/data/media` in the Docker image. |
| `TIME_ZONE` | `Asia/Dhaka` | Display time zone. |
| `LOG_LEVEL` | `INFO` | Application log level. |
| `SECURE_SSL_REDIRECT` | `False` | Redirect HTTP to HTTPS. |
| `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | `False` | Set to `True` when serving over HTTPS. |
| `CSRF_TRUSTED_ORIGINS` | empty | For example `https://assetguard.example.com`. |
| `USE_X_FORWARDED_PROTO` | `False` | Set to `True` only behind a proxy that always overwrites `X-Forwarded-Proto`. |
| `USE_X_FORWARDED_FOR` | `False` | Set to `True` only behind a proxy that adds the visitor's address to `X-Forwarded-For`. Without it, everyone behind the proxy shares one sign-in limit. |
| `SITE_URL` | empty | The address people open, such as `https://assetguard.example.com`. Links in emails start with it. |
| `OWN_NETWORKS` | empty | Addresses and networks of the AssetGuard server, separated by commas. They are never scanned. |
| `SCANNER_TOOLS_DIR` | `backend/.tools` | Where the scanning tools are. Set in the Docker image. |
| `SCANNER_TOOLS_USER` | empty | Run scanning tools as this user. Set in the Docker image. Elsewhere the scan worker needs the rights `CAP_SETUID`, `CAP_SETGID` and `CAP_KILL` for it. |
| `EMAIL_HOST`, `EMAIL_PORT` | empty, `587` | Your mail server. Email is off until this and `SITE_URL` are set. |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | empty | Sign-in for the mail server. |
| `EMAIL_USE_SSL` | `False` | `True` for port 465. Otherwise the connection uses STARTTLS; set `EMAIL_USE_TLS=False` only for a server on the same machine. |
| `DEFAULT_FROM_EMAIL` | the mail user | The sender of the emails. |
| `EMAIL_BACKEND` | SMTP | `django.core.mail.backends.console.EmailBackend` writes emails to the terminal, to try the feature without a server. |

`manage.py` defaults to `config.settings.development`; WSGI/ASGI servers and the Docker image default to `config.settings.production`.

Docker only, used when no administrator exists yet: `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `ADMIN_EMAIL`.

## Audit and evidence

Apply migrations before starting the updated server. Never publish the evidence directory through the proxy. The application checks each download and logs it. If the proxy serves profile pictures, limit it to `/media/profile_pictures/`.

The audit log and password-link request limits use the last forwarded address only when both proxy settings are enabled. Use them only behind a trusted proxy configured as described above.

The optional `python manage.py prune_audit` job permanently removes expired entries. By default PostgreSQL keeps at least one calendar year. A longer `audit_retention_days` entry in the system settings table extends this period.

## Deployment

### Docker (recommended)
```bash
docker run -d -p 8001:8001 --name assetguard \
  -v assetguard-db:/var/lib/postgresql/data \
  -v assetguard-data:/data \
  -e ALLOWED_HOSTS=assetguard.example.com \
  boniyeamin/assetguard:latest
```

### Gunicorn
```bash
export DJANGO_SETTINGS_MODULE=config.settings.production
pip install -r requirements/production.txt
python manage.py migrate
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 127.0.0.1:8001 --workers 3
```
Put Nginx or another HTTPS proxy in front of it, and run it under systemd for automatic startup.

## Background worker

Workers run scans and scheduled jobs. The Docker image starts one for each queue. Without Docker, keep both running beside Gunicorn, for example as systemd services:

```bash
DJANGO_SETTINGS_MODULE=config.settings.production python manage.py procrastinate worker --queues maintenance
DJANGO_SETTINGS_MODULE=config.settings.production python manage.py procrastinate worker --queues scans
```

In development, `make worker` in `backend/` serves both queues. Running more than one worker is safe.

| Job | When | By hand |
|---|---|---|
| Remind the assigned person before an auto-close | Every hour | `send_auto_close_reminders` |
| Close due reports, reopen expired risk acceptances | Every hour | `auto_close_bugs` |
| Save the daily totals for the dashboard | 23:55 in the time zone of General Settings | `take_daily_snapshot` |

Running a job by hand as well has no extra effect. With Docker: `docker exec assetguard entrypoint.sh manage auto_close_bugs`. If the worker is stopped at 23:55, the totals of that day are missing and cannot be rebuilt; the other jobs catch up within an hour.

When a job fails for good, every Super Admin gets a notification, once until they read it. The reason is in the log. Failed jobs are kept, and accounts with access to Django admin see them under **Procrastinate jobs**.

## Logging

The application, Gunicorn and PostgreSQL log to the console. With Docker, read them with `docker logs assetguard`.

Known limitations are listed in the [security notes](../security/README.md).

## Troubleshooting

### Database Issues
If you encounter database inconsistencies during development:
```bash
# Reset the entire database (Development ONLY)
python manage.py flush  

# Fix migration history issues
python manage.py migrate --fake-initial  
```

### Static Files Not Loading
Ensure you collect static files in production environments:
```bash
python manage.py collectstatic
```

### Permission/Access Issues
If users cannot access certain features:
1. Check the user's assigned role and cross-reference with the [Workflows & Roles guide](../user-guide/workflows.md).
2. Verify their login status and session timeout.
3. Check the Audit Logs within the application (Super Admin only) for explicit permission denial errors.
