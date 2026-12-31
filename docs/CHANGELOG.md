# Changelog

Notable changes to this project, following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed
- A cancelled scan stops within seconds, also while a tool is running. A scan pauses when the scan times of its target end, and continues by itself after a restart or crash.
- Scans of an approved target now find machines, open TCP ports, subdomains, websites with their software, and TLS certificates, and add them to the assets. The pages to start a scan follow in a later step.
- **Docker, when updating:** the database inside the image now needs a password, which is generated at the first start and kept in `/data/db_password`. Existing databases get it automatically. Remove `DATABASE_URL` if you had set it to the database inside the container. For `psql`, use `docker exec -u postgres`.
- An asset that has vulnerabilities can no longer be deleted. Retire it instead: its vulnerabilities and history are kept.
- Two records of one machine or website can be merged from the asset page by people who may retire assets.
- The asset page lists addresses and services. Updating copies the present domain and server IP there when they are valid addresses.
- The dashboard is now an overview: open critical and high problems, overdue ones, open problems by severity and age, and the 10 assets with the highest risk. Every number opens the matching list. The profile card and recent activity were removed.
- Severity has new colours, from dark to light red, that are easier to tell apart.
- **When updating:** a background worker now sends auto-close reminders, closes due reports, reopens expired risks and saves the daily totals. The Docker image starts it. Other installations must install the new requirements, run migrations and start the worker; see the deployment guide. Remove old cron entries: `scripts/run_daily_jobs.sh` no longer exists.
- Roles can include viewing scans, and starting and cancelling them. The Security Team role receives both when updating. The scan pages follow in a later step.
- Super Admins get a notification when a background job fails and will not be tried again.
- An auto-close reminder is sent once in each waiting period and shows the date and time in the organization's time zone. Accepted risks also expire on that zone's date.
- Run `make migrate` in `backend/` before updating. New and reopened vulnerabilities receive calendar deadlines by severity. Raising severity can shorten a deadline. Reopening keeps the old deadline in status history. Existing deadlines are unchanged by migration.
- General Settings combines application details, support contact, time zone, SLA days, evidence limits and audit retention. Old settings links open this form. Inactive notification and security controls have been removed. Existing stored values remain.
- Retest Pending now shows only records ready for retest. Open includes triaged findings and fixes awaiting verification. This can increase counts and asset risk scores.
- Team reports fetch member counts in one query. Both PDF exports share a layout. CSV exports mark potential formulas as text.
- Run `make migrate` in `backend/` before creating assets or vulnerabilities. Locked yearly counters prevent duplicate codes during parallel creation.
- New evidence files have a 5 MB limit. AssetGuard checks the extension and file contents, then stores the upload under a random name. Existing uploads stay in place. Removing evidence now hides it and keeps the file for review. Use the vulnerability page for file actions. Django admin shows metadata only.
- Only Super Admins can open the Activity Log, including installations where a custom role previously had access. Filter by username, record, action and date. Asset and vulnerability changes, settings, exports and evidence access now appear in the log.
- Apply migrations before starting the updated app. Keep evidence files off public media routes. Old direct links are replaced by permission-checked downloads on vulnerability pages.
- Vulnerability changes follow the status table and preserve history. Rejection, reopening and risk acceptance need a reason. Notification actions require POST.
- Run migrations before starting the updated app. Unknown statuses move to Triaged with the original value in history. Existing reports default to manual. Review previously accepted risks without dates, as only dated acceptances reopen automatically. Run `python manage.py auto_close_bugs` daily for both deadlines.
- The user list now fits phone screens. Clear filters in one click and select users to show bulk actions.
- **Before updating:** people now see only what their role allows. Software Team users see work assigned to them and their teams' assets; Project Owners see the assets they own. Set the teams and the project owner of each asset, or these users will see empty lists.
- Super Admins delete assets and accept risks; Security Team users no longer do.
- New users without a chosen role get Software Team, which has less access, instead of Security Team.
- **After updating:** present team members become Team Member. Choose the leaders on each team page.
- The product is now shown as Ariba AssetGuard. Docker image, database and folder names stay the same.
- Repository split into `backend/` (application and tests), `infra/` (Docker) and `docs/`. An existing `.env` belongs in `backend/`.
- Django apps moved under `backend/apps/`, shared code under `backend/core/`. App labels and database tables are unchanged.
- Settings split into `config.settings.development`, `production` and `test`. The `DEBUG` variable is no longer read.
- Requirements split into `requirements/base.txt`, `development.txt` and `production.txt`.
- Development and tests use PostgreSQL, started with `make db-up`, instead of SQLite. To keep using data from an old `db.sqlite3`, export it with `dumpdata` first.
- `psycopg` 3 replaces `psycopg2`.
- Users have one switch, Active, instead of Active and Status. **Before updating:** users whose status is Inactive will no longer be able to sign in, and emails must be unique. The update stops without changing anything if two users share an email or no active Super Admin would remain.
- In the Django admin, roles, access, passwords and deletion of users are read-only; use the Users page.
- Django upgraded from 5.1.6 to 5.2 LTS.
- Docker: settings passed with `docker run -e` are respected, the web process no longer runs as root, uploads are stored in the `/data` volume, and logs go to `docker logs`.
- All Docker files moved to `infra/docker/`. Build with `docker build -f infra/docker/Dockerfile .` from the repository root.
- Python code formatted with Ruff.
- Documentation reorganised by topic and corrected where it described features that do not exist yet.

### Fixed
- "Highest-risk assets" ranks by risk score. It showed the newest assets.
- The personal menu stays closed when outside styles cannot be loaded.
- The team list keeps its type and status filters on the next page.
- The page header names the current page. It always said "Dashboard".
- Pages fit on a phone, and the menu button shows its icon.
- Menus show one arrow instead of two, and opening the personal menu no longer causes a script error.
- The page header shows the signed-in person on the pages for editing and deleting a user, not that user.
- A critical vulnerability reported from an asset page notifies the same people as any other.
- The asset report shows the number of vulnerabilities, which was always empty.
- The audit log page answers "not allowed" instead of failing for people without access.
- Removing a team member needs a POST request, and member actions no longer fail when signed out.
- Deleting a team shows a confirmation.
- The dashboard no longer says that all actions are logged; the audit log is not finished yet.
- Users can no longer take the email of another user, which broke sign-in for that person.
- The start page opens the dashboard for signed-in users instead of the sign-in page.
- The change password page shows why a password was refused, and the user list keeps its filters on the next page.
- Vulnerability status history records the real previous status.

### Security
- Pages load only the application's own files, and work without internet access. A Content-Security-Policy refuses anything else, including inline scripts.
- Every page, action and download checks permissions. Before, any signed-in user could view and change all assets and vulnerabilities, and export them.
- Closing, reopening, starting work and deleting evidence need a POST request.
- Someone who manages users, roles or a team cannot give or take over more access than they have.
- Activating and deactivating users needs a POST request, which CSRF protection covers. Profile pictures are limited to images up to 5 MB.
- Repeated failed sign-ins are limited. Changing your own email needs your current password.
- Deactivating a user ends their sessions, and the last active Super Admin is protected.
- `SECRET_KEY` has no production default; the Docker image generates one per installation.
- New Docker installations get a random administrator password instead of `admin123`. Existing installations keep their password: change it if it is still `admin123`.

### Added
- Scan targets: the addresses, ranges and domains you may scan, with approval by a Super Admin, exclusions, speed limits, allowed times and CSV import. The Security Team role can add targets after `make migrate`. Scanning follows in a later version.
- "Create Team" in the User Management menu.
- Invite users by email, and "Forgot your password?" on the sign-in page. Both need a mail server; see the deployment guide.
- An end date for accounts. After that day the user can no longer sign in.
- A list of accounts that nobody has used for 90 days.
- Choose the teams of a new user, and the role in them, while creating the user.
- Activity Log: who signed in, and who changed which user, role or team. Entries cannot be changed or deleted, even in the database.
- User Management menu: all users, add user, inactive users, roles and permissions, teams.
- User list: totals, teams, more filters, CSV export, and one action for several users.
- Sign a user out on all devices. The delete page explains what is lost and offers deactivation instead.
- Roles can be created and edited, with permissions chosen from a list. The five existing roles are built in, and users keep theirs.
- Team members have a role in each team, such as Team Leader or Team Member. Several people can be added at once.
- People who may create teams, by default everyone except Management Viewers, lead the teams they create.
- Super Admins can reset a user's password. New users and users with a reset password must choose their own after signing in.
- AssetGuard logo and a new sign-in page that works without internet access.
- Continuous integration, Ruff linting, `docker-compose.yml`, `Makefile`, and tests for pages and the vulnerability workflow.
