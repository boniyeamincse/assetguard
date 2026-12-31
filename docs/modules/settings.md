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
| General | Organisation and time zone |
| Deadlines, notifications, scan profiles | How work is handled |
| System health | `/settings/server-monitor/` |

## Rules

- SLA-2: a change affects only new vulnerabilities. See [Deadlines](../product/rules.md#5-deadlines)
- Every setting shown must have a real effect
- Passwords and keys are not stored here

## Works with

- **[vulnerabilities](vulnerabilities.md):** deadline days
- **[notifications](notifications.md):** reminders
- **[audit](audit.md):** records every change

## Progress

The activity log records changed settings. Several options still have no effect. See defect 16 in [known defects](../development/known-defects.md). Step 1.9 in [phase 1](../development/plan/phase-1.md).
