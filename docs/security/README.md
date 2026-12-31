# Security Notes

## In place
- Django authentication, password hashing and password validators.
- CSRF middleware, ORM queries and template auto-escaping.
- Every page, action and download checks [permissions](scanner-security.md#permissions). Lists, counts and reports include only visible records. A test fails when a new page has no permission.
- Nobody can give or take over more access than they have (ACC-8).
- Unique emails, a limit on failed sign-ins, and temporary passwords that must be changed.
- No default secret key or administrator password in production.

- Only Super Admins can search the [activity log](../modules/audit.md). PostgreSQL enforces the retention period.
- Status changes follow the [status table](../product/rules.md#2-vulnerability-status).
- Evidence downloads check permissions and record access. Keep evidence files outside public media routes, including at the reverse proxy.

## Known Limitations

- Evidence checks enforce file size and format. They do not detect malware. Treat downloaded files as untrusted. Existing uploads retain their previous storage names and have not been revalidated.

To report a vulnerability, see [SECURITY.md](../../SECURITY.md).
