# Architecture & Models

## Project Layout

Django code lives in `backend/` and container files in `infra/`. Paths below are relative to `backend/` unless they start with `infra/`.

| Path | Contents |
|---|---|
| `apps/` | Django apps. App labels have no prefix (`accounts`, not `apps.accounts`), so tables and migrations keep their names. |
| `core/` | Code shared by several apps: permissions, page sizes, helpers. |
| `core/jobs.py` | Queued and scheduled jobs. Each app lists its own in `tasks.py`; `make worker` runs them. |
| `scanner/` | The scanning engine. Only the scope check exists. The apps never import it. |
| `config/settings/` | `base`, `development`, `production` and `test` settings. |
| `templates/`, `static/` | Shared templates and assets. |
| `tests/` | Tests that span several apps. App-specific tests live in the app. |
| `infra/docker/` | `Dockerfile`, Compose file, container entrypoint and process supervision. Build from the repository root. |
| `scripts/` | Maintenance scripts. |

In the larger apps, **views** handle HTTP, **services** change data, and **selectors** read it. For example, every vulnerability status change goes through `apps/vulnerabilities/services/workflow.py`.

## Database Models

AssetGuard utilizes a relational database structure designed around its core entities.

### Core Models
- **User**: Custom user model extending Django's AbstractUser with one role. **Role** holds the permissions, and **Membership** gives a user a role in a team.
- **Team**: Team management with member assignments and team types.
- **Asset**: Tracks software/IT systems, components, and their criticality.
- **Target** and **Exclusion**: Addresses that may be scanned, their approval, and what must never be contacted.
- **Vulnerability**: Main bug/vulnerability tracking entity mapping to Assets.
- **VulnerabilityComment**: Discussion threads attached to vulnerabilities.
- **VulnerabilityEvidence** keeps the display name, private storage path, detected type and byte count. The default manager excludes rows with a deletion timestamp. Deleting an uploader or remover account clears the corresponding user link.
- **VulnerabilityStatusHistory**: Audit trail of when and who changed a vulnerability's status.
- **RetestResult**: Records of security team retest outcomes (pass/fail).
- **AuditLog**: Comprehensive system-wide activity logging.

## URL Structure

### Authentication & Account
- `/accounts/login/`
- `/accounts/logout/`
- `/accounts/profile/`
- `/accounts/change-password/`

### Dashboard
- `/dashboard/`

### Core Management Modules
- `/accounts/users/`
- `/teams/`
- `/assets/`
- `/targets/`
- `/vulnerabilities/`
- `/reports/`
- `/audit/logs/`

## API & Extensions
Currently, AssetGuard uses standard Django views and the built-in admin for configuration. If REST API support is required for external integrations, it is recommended to implement Django REST Framework (DRF) endpoints mapping to these core models.
