# User Interface

Status: planned.

## Principles

- Original design, built from the existing AssetGuard theme. Do not copy the layout, text, icons or screenshots of another product.
- Server-rendered Django templates, with htmx for live progress. No separate frontend application.
- All CSS, JavaScript, fonts and icons are served from `static/vendor/`. Today they load from public CDNs, so pages lose their styling without internet access; phase 1 fixes this.

## Navigation

| Menu | Pages | Roles |
|---|---|---|
| Overview | Dashboard | All, limited to the data each role can see |
| Discovery | Latest changes, discovered hosts and subdomains | Super Admin, Security |
| Targets | List, add, import, detail, approval queue | Super Admin, Security |
| Assets | List, detail | All, limited by role |
| Scans | List, new scan, detail, schedules | Super Admin, Security |
| Vulnerabilities | List, detail | All, limited by role |
| Remediation | My Work, Team Board, Plans, Requests | All, limited by role; see [remediation pages](../modules/remediation.md#pages) |
| Reports | Create, download, compare scans | All, limited by role |
| Settings | Users, teams, scan profiles, SLA, rule updates, system health, audit log | Super Admin |

## Main pages

### Overview
Open vulnerabilities by severity, assets with the highest risk, running scans, overdue items, recent discovery changes, and the trend of open and fixed vulnerabilities.

### Target detail
Scope and exclusions, approval state and who approved it, scan window, speed limit, assets found, and scan history. The scan button is disabled, with the reason shown, until the target is approved.

### Asset detail
A header with the address, owner, criticality and risk score, then these tabs:

1. **Vulnerabilities**: grouped by severity
2. **Services**: port, protocol, product, version, first and last seen
3. **Web**: URLs, technologies and certificates
4. **History**: scans and changes

### New scan
Choose a target or asset, choose a profile, then review the exact scope, exclusions and speed before starting.

### Scan detail
Current stage, progress, elapsed time, live counts by severity, and a cancel button. When finished: results, comparison with the previous scan, and any stage that failed or was skipped.

### Vulnerability detail
Summary, severity and score, location, evidence, impact, recommended fix, references, assignment, due date, comments and status history. Actions: create or open its task, change severity, report or confirm a false positive, request risk acceptance, retest.

### First page after sign-in
Engineers open on My Work, team leaders on Team Board, and everyone else on Overview.

## States every list needs

Loading, empty with a next step, no filter results, error, and no permission. Lists support search, filters, sorting and pages; filters are kept in the URL so a view can be shared.
