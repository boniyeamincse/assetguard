# Audit

## In short

Audit keeps a record of important actions: who did what, and when.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin only | Searches the record |

## Example

Someone asks who approved scanning the payment servers. The audit log shows the name, time and reason. Nobody can change or delete that entry in the application.

## Information it keeps

- **Audit entry:** user, action, record, old and new value, time, address and browser. Names are kept as text, so an entry stays readable after the user or record is deleted

## Pages

| Page | Purpose |
|---|---|
| Activity Log | `/audit/logs/`. Filter by username, record label or ID, action and dates. Also linked from each user's page |

## Rules

- [Audit](../product/rules.md#9-audit)
- [What is recorded](../security/scanner-security.md#audit-log)

## For developers

```python
record(actor, 'user.created', user, label=user.username, new={'role': role})
```

- Call it in a service, inside the transaction of the change. The address and browser are added by themselves.
- Add a new action to `apps/audit/actions.py` first. An unknown action is an error.
- Never pass passwords, tokens or file contents. A name typed at a failed sign-in is not stored either, because people type passwords there by mistake.
- PostgreSQL blocks direct updates and deletes. Deleting an account clears its foreign key and preserves the username. Run migrations before deploying the new code.
- The maintenance command `python manage.py prune_audit` deletes only entries older than the configured `audit_retention_days` system setting, with a minimum and default of one calendar year. It uses the database view `audit_expired`. No web page can start this job.
- The log uses the last forwarded address only with both proxy flags enabled. Otherwise it records the connecting address.

## Works with

- **[accounts](accounts.md):** sign-ins and role changes
- **[targets](targets.md):** approvals
- **[remediation](remediation.md):** decisions

## Progress

The log records sign-ins, failures and sign-outs, changes to users, roles, teams, memberships, assets, vulnerabilities and settings, evidence uploads, downloads and deletion, and user list and report exports. Entries for later modules will be added with those modules.
