# Audit

## In short

Audit keeps a permanent record of important actions: who did what, and when.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin, or a role with "View the audit log" | Searches the record |

## Example

Someone asks who approved scanning the payment servers. The audit log shows the name, time and reason. Nobody can change or delete that entry in the application.

## Information it keeps

- **Audit entry:** user, action, record, old and new value, time, address and browser. Names are kept as text, so an entry stays readable after the user or record is deleted

## Pages

| Page | Purpose |
|---|---|
| Activity Log | `/audit/logs/`. Filters: person or record, action, dates. Also linked from each user's page |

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
- A database trigger refuses every change and deletion. Only the link to a deleted user may become empty.

## Works with

- **[accounts](accounts.md):** sign-ins and role changes
- **[targets](targets.md):** approvals
- **[remediation](remediation.md):** decisions

## Progress

Recorded today: sign-ins, failures and sign-outs; every change to users, roles, teams and team members; downloads of the user list.

Not yet: vulnerabilities, assets, settings, reports and evidence, and removing entries past the configured age. Step 1.6 in [phase 1](../development/plan/phase-1.md).
