# Settings

## In short

Settings holds the choices an organisation makes, such as how many days a critical problem may stay open.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin | Changes settings and checks system health |

## Example

The default deadline for high severity is 7 days. The organisation changes it to 5. New vulnerabilities use 5 days; existing deadlines stay as they were.

## Information it keeps

- **Setting:** name, value and type
- **Main settings:** organisation, time zone, deadline days, upload size, how long data is kept

## Pages

| Page | Purpose |
|---|---|
| General | Application name and version, organisation, support contact, time zone, SLA days, evidence and audit retention |
| System health | `/settings/server-monitor/` |

## Rules

- SLA-2: a change affects only new vulnerabilities. See [Deadlines](../product/rules.md#5-deadlines)
- Every setting shown must have a real effect
- Passwords and keys are not stored here

## Works with

- **[vulnerabilities](vulnerabilities.md):** deadline days
- **[vulnerabilities](vulnerabilities.md):** evidence upload limit
- **[audit](audit.md):** records every change

## Progress

General Settings handles the old Platform, Security and Notification URLs. Existing unused keys stay in the database. Django admin directs edits to the same validated form. Changes are audited. Only users with `settings.manage` can save changes.

The sidebar shows the application name, version, organisation and optional support link. Signed-in pages use the configured time zone, initially the deployment time zone. SLA days default to 2, 7, 15 and 30 from critical to low. Informational findings have no initial deadline. Evidence defaults to 5 MB per upload and can be reduced to 1 MB. Audit retention defaults to 365 days with a minimum of one calendar year enforced by PostgreSQL.
