# Dashboard

## In short

The dashboard shows what needs attention first, and whether things are getting better.

## Who uses it

| Person | What they do |
|---|---|
| Super Admin and Security Team | See the highest risks and what is stuck |
| Project Owner | See their own assets |
| Management Viewer | Follow the trend and deadlines |

## Example

The Security Team opens Overview and sees 3 critical problems, 2 of them overdue. Selecting the number opens exactly those 2.

## Information it keeps

- **Daily snapshot:** totals for each day, for the organization and each assigned team, by severity. Saved by the worker at 23:55 in the organization's time zone; used for trends

## Pages

| Page | Purpose |
|---|---|
| Overview | `/dashboard/` |
| My Work, Team Board | Part of [remediation](remediation.md) |

## Rules

- Every number links to a list with the same count
- ACC-4: people see only their own part. See [Access rules](../product/rules.md#1-access-rules)
- [Chart rules and colours](../product/dashboard.md#chart-rules)

## Works with

- **[vulnerabilities](vulnerabilities.md):** counts and ages
- **[assets](assets.md):** risk scores
- **[scans](scans.md):** recent activity

## Progress

The dashboard limits counts and recent records to what the viewer can see. Overview and the daily snapshot were built in step 1.10. Trends follow in step 5.1 in [phases 5 and 6](../development/plan/phase-5-6.md). Full design: [dashboards and charts](../product/dashboard.md).
