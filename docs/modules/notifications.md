# Notifications

## In short

Notifications tells people when something needs their attention.

## Who uses it

| Person | What they do |
|---|---|
| Everyone | Reads messages, marks them as read, chooses reminder preferences |

## Example

A critical task is due tomorrow, so its engineer gets a reminder. It is not finished in time: the team leader is told, and one day later the Security Team as well.

## Information it keeps

- **Notification:** who it is for, what happened, a link, and whether it was read

## Pages

| Page | Purpose |
|---|---|
| Notification list | `/notifications/` |

## Rules

- REM-6 to REM-8: reminders and escalation. See [Remediation](../product/rules.md#6-remediation)
- A message never contains evidence or secrets
- A person is told only about records they may see

## Works with

- **[remediation](remediation.md):** deadlines and assignments
- **[vulnerabilities](vulnerabilities.md):** new critical problems and reopened ones
- **[settings](settings.md):** reminder days and mail server

## Progress

Marking one or all messages as read and deleting a message require a signed-in POST with a CSRF token. Super Admins are told when a background job fails for good. The message leaves out the error, which may hold secrets. The assigned person is reminded once before a report auto-closes. Other reminders and optional email come in step 4.6 in [phase 4](../development/plan/phase-4.md).
