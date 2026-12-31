# Audit

## In short

Audit keeps a permanent record of important actions: who did what, and when.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin | Searches the record |

## Example

Someone asks who approved scanning the payment servers. The audit log shows the name, time and reason. Nobody can change or delete that entry in the application.

## Information it keeps

- **Audit entry:** user, action, record, old and new value, time and address

## Pages

| Page | Purpose |
|---|---|
| Audit log | `/audit/logs/`, Super Admin only |

## Rules

- [Audit](../product/rules.md#9-audit)
- [What is recorded](../security/scanner-security.md#audit-log)

## Works with

- **[accounts](accounts.md):** sign-ins and role changes
- **[targets](targets.md):** approvals
- **[remediation](remediation.md):** decisions

## Progress

**The page exists, but nothing is recorded yet.** Step 1.6 in [phase 1](../development/plan/phase-1.md).
