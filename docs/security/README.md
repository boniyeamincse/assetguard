# Security Notes

## In place
- Django authentication, password hashing and password validators.
- CSRF middleware, ORM queries and template auto-escaping.
- Every page, action and download checks [permissions](scanner-security.md#permissions). Lists, counts and reports include only visible records. A test fails when a new page has no permission.
- Nobody can give or take over more access than they have (ACC-8).
- Unique emails, a limit on failed sign-ins, and temporary passwords that must be changed.
- No default secret key or administrator password in production.

## Known Limitations

- Evidence uploads are not yet restricted by file type or size.
- Uploaded files are not served when `DEBUG=False`; the proxy must serve `/media/`, and should require authentication to do so.
- The audit log page exists, but application actions are not recorded in it yet.
- Any text is accepted as a vulnerability status.
- Someone with the direct address of an evidence file can open it without a permission check in development, where files are served.

To report a vulnerability, see [SECURITY.md](../../SECURITY.md).
