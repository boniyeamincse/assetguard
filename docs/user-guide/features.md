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
- Key statistics and metrics
- Vulnerability severity breakdown
- Asset risk scoring
- Recent activity
- Top risky assets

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
- Evidence uploads of up to 5 MB each. Choose JPG, PNG, GIF, PDF, UTF-8 TXT or CSV, DOCX or XLSX. Convert older DOC files to DOCX before uploading.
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

### Audit
- Audit log page for people with that permission
- Recording of application actions is not implemented yet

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
