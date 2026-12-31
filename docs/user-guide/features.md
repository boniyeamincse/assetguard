# AssetGuard Features & Modules

AssetGuard is composed of several integrated Django apps that handle everything from user management to vulnerability tracking.

## App Modules

### Accounts
- User authentication (login/logout)
- User profile management
- User management
- Roles with permissions you choose
- Password change functionality

### Dashboard
- Open critical and high problems, and overdue ones with the oldest
- Open problems by severity and by age
- The 10 assets with the highest risk score
- Filters by assigned team and asset criticality
- Every number opens the list behind it; every chart can be shown as a table

### Scan targets
- Addresses, network ranges and domains that may be scanned, added one by one or from a CSV file
- Approval by a Super Admin, with an optional last day, and a record of who allowed it and why
- Exclusions: addresses, subdomains and web paths that are never contacted
- A speed limit and allowed times for each target

Scanning itself is not built yet.

### Teams
- Team creation and management
- Team members, each with a role in the team
- Team type classification
- Team filtering and search

### Assets
- Asset registration and lifecycle
- Asset type and criticality management
- Vulnerability tracking per asset
- Risk score calculation
- Asset status management

### Vulnerabilities
- Vulnerability reporting
- Bug type classification
- Severity and priority assignment
- Status workflow management
- Deadlines use calendar days from creation or reopening. Higher severity can shorten a deadline. Lower severity never extends it.
- Evidence uploads of up to 5 MB each by default. Check the upload form for your organisation’s limit. Choose JPG, PNG, GIF, PDF, UTF-8 TXT or CSV, DOCX or XLSX. Convert older DOC files to DOCX before uploading.
- Use the vulnerability page to download or remove evidence. Removing a file hides it from the list and disables the download link. The file and audit history are retained.
- Comment and discussion threads
- Retest workflow and results

### Reports
- Asset-wise vulnerability reports
- Severity-wise breakdown
- Status-wise reports
- Overdue vulnerability reports
- CSV export functionality
- Print-ready reports

### Settings
- Open Settings → General Settings to change the sidebar identity, support email, time zone, SLA days, evidence limit and audit retention.
- By default, critical findings have 2 days, high 7, medium 15 and low 30. Informational findings have no deadline. Settings changes leave existing deadlines intact.

### Audit
- Only Super Admins can view the activity log.
- Settings changes are recorded. The cleanup command respects the configured retention period and keeps at least one calendar year.

## Security Features

- Django's built-in authentication system
- CSRF protection on all forms
- SQL injection prevention (ORM)
- XSS prevention (template auto-escaping)
- Server-side input validation
- Secure password hashing (PBKDF2)
- Status history for vulnerabilities
- Sessions expire after 24 hours
- Permission check on every page, action and download

See the [security notes](../security/README.md) for known limitations.

## Performance Optimization

- Pagination on all list views (20-50 items per page)
- Database query optimization
- Static file caching
- Template caching ready
