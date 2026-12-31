# Security Notes

## In place
- Django authentication, password hashing and password validators.
- CSRF middleware, ORM queries and template auto-escaping.
- User, team and settings management restricted to super admins.
- Unique emails, a limit on failed sign-ins, and temporary passwords that must be changed.
- No default secret key or administrator password in production.

## Known Limitations

- Evidence uploads are not yet restricted by file type or size.
- Uploaded files are not served when `DEBUG=False`; the proxy must serve `/media/`, and should require authentication to do so.
- The audit log page exists, but application actions are not recorded in it yet.
- Closing, reopening and deleting evidence accept GET requests, which CSRF protection does not cover.
- Role checks do not yet cover every asset and vulnerability action.


To report a vulnerability, see [SECURITY.md](../../SECURITY.md).
