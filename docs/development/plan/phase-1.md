# Phase 1: Secure Foundation

Rules: [business rules](../../product/rules.md). Defects: [known defects](../known-defects.md).

## 1.1 PostgreSQL for development and tests

**Build**
- `infra/docker/dev-db.yml`: PostgreSQL 15 on `127.0.0.1:5433`, with `make db-up` and `make db-down`
- Replace `psycopg2-binary` with `psycopg[binary]` 3; record the LGPL review as the licensing policy requires
- Development and test settings use `DATABASE_URL`, with this database as the default; CI starts PostgreSQL 15
- CI checks dependency licenses against the licensing policy
- Update `.env.example`, README and CONTRIBUTING

**Done when** all current tests pass on PostgreSQL locally, and nothing refers to SQLite as the default.

**Remaining:** confirm that CI passes after the first push. The owner chose to push later, once the serious defects are fixed.

## 1.2 Account safety

**Build**
- Unique email, ignoring case. Before adding the constraint, the migration stops with a list of duplicates; it never changes emails itself
- A form for the profile page. Changing one's own email needs the current password
- Make `is_active` the only login switch: migrate `status='inactive'` to `is_active=False`, then remove `status`
- Deactivating a user ends their sessions; the last active Super Admin cannot be deactivated, deleted or lose the role
- Limit repeated failed sign-ins for each account and address

**Tests:** defects 2 and 3; duplicates differing only in case; last Super Admin; sign-in limit and its reset.

## 1.2a Account management

Added at the owner's request to complete the sign-in and account pages.

**Build**
- Super Admins reset a password; the temporary password is shown once and must be changed
- New users must also change the password they were given
- Activate, deactivate and reset only through POST
- Errors on the change password page; filters kept in the user list; picture limit

**Tests:** each action by role and by GET; pages closed until the password is changed; sessions ended.

## 1.3 Roles, permissions and team members

**Build**
- `Role` model (`code`, `name`, `kind`, `scope`, `permissions`), with the five existing roles and the team roles Team Leader and Team Member built in. Users keep their role
- `core/permissions/catalog.py`: the list of permissions. `policy.py`: `can(user, code, obj=None) -> bool`, the only place that decides
- `Membership` model (`team`, `user`, `role`, `joined_at`), keeping `Team.members` through it. The migration keeps every current member
- Services for roles, users, teams and members that apply ACC-8 to ACC-10
- Pages to create and edit roles, and to give each team member a role

**Tests:** migration with existing users and members, in both directions; several leaders; a leader in one team is not a leader in another; nobody gives more access than they have.

## 1.4 Permissions on every page

**Build**
- `Asset`, `Vulnerability` and `Team` querysets with `allowed(user, code)`, used by every page, count and report
- View mixins and a decorator that apply ACC-3, used by every view, report and download
- Templates and menus hide actions the user cannot perform
- Until phase 4 adds tasks, "assigned" uses the vulnerability's current user and team fields

**Tests:** one table-driven test with every role and every code; every URL with every role; counts and exports limited to visible records. A test fails if a new URL has no permission entry.

## 1.5 Safe actions and status rules

**Build**
- `require_POST` for the notification actions, the last changes possible with GET, and forms with CSRF tokens instead of links
- One `transition()` service that applies the status table; remove other writes to `status`
- Move `resolve` and `retest` to the new flow. Data migration: any unknown status becomes `triaged`, with a history entry

**Tests:** every allowed change; every other pair refused; GET changes nothing for all action URLs; two simultaneous changes leave correct history.

## 1.6 Audit log

**Build**
- `audit.services.record(actor, action, obj, old=None, new=None, request=None)`, called from services in the same transaction
- Text `record_id` with a record label, so entries stay readable after deletion
- Client address taken from the proxy header only when `USE_X_FORWARDED_PROTO` is on
- Database trigger that refuses UPDATE, and DELETE except by the retention job
- Page: Super Admin only, with filters by user, action, record and date

**Tests:** AUD-1 to AUD-3; a rolled-back change leaves no entry; other roles get 403.

## 1.7 Evidence files

**Build**
- Accept jpg, png, gif, pdf, txt, csv, docx and xlsx up to 5 MB, checking content as well as name. Old `doc` files are dropped
- Random stored names; the original name is kept only as text
- Permission-checked download view, sent as an attachment with `nosniff`. No public media URL
- Soft delete with an audit entry

**Tests:** wrong content behind an allowed name; too large; path characters in names; download by each role.

## 1.8 Known defects and query limits

**Build**
- Fix defects 8, 10, 13, 17 and 18, each starting from a failing test
- Use STA-4 as the only definition of open
- Asset, vulnerability, team and report lists run a fixed number of queries

**Tests:** one for each defect; query count with 10 and 100 records is equal; 20 parallel creations give 20 different codes.

## 1.9 Working settings and SLA days

**Build**
- A typed settings service with defaults and validation: organisation, support email, time zone, SLA days, evidence size, retention
- Merge Platform and General. Remove options that do nothing
- New vulnerabilities get their deadline from SLA-1 to SLA-4

**Tests:** invalid values refused; each remaining setting changes behaviour; deadline for each severity.

## 1.10 Offline interface and first overview

**Build**
- Bootstrap, icons, font and htmx in `static/vendor/`, with entries in `THIRD_PARTY_NOTICES.md`. Remove jQuery if unused
- A Content-Security-Policy allowing only the application's own files; move inline scripts to files
- `static/css/tokens.css` with the new colours, and the chart components
- OV-1, OV-2, OV-5, OV-8, OV-9 and AS-1 from [dashboards](../../product/dashboard.md)
- `DailySnapshot` and a `take_daily_snapshot` command

**Tests:** no external address in any rendered page; each number equals its linked list, for every role; at most 15 queries; running the snapshot twice changes nothing.

**Check by eye:** desktop and phone width, no data, one record, and long names.
