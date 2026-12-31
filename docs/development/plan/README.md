# Development Plan

Backend first. Work on one step at a time, in order. This table is the only record of progress.

- **Status:** `todo`, `doing`, `done` or `blocked`
- **Next step:** run `make next` in `backend/`
- A step is `done` only when its "Done when" list is met and `make check` passes.

| Step | Title | Needs | Status |
|---|---|---|---|
| 1.1 | PostgreSQL for development and tests | - | todo |
| 1.2 | Account safety | 1.1 | todo |
| 1.3 | Team leaders | 1.1 | todo |
| 1.4 | Permission policy | 1.2, 1.3 | todo |
| 1.5 | Safe actions and status rules | 1.4 | todo |
| 1.6 | Audit log | 1.4 | todo |
| 1.7 | Evidence files | 1.4, 1.6 | todo |
| 1.8 | Known defects and query limits | 1.5 | todo |
| 1.9 | Working settings and SLA days | 1.6 | todo |
| 1.10 | Offline interface and first overview | 1.8, 1.9 | todo |
| 2.1 | Targets and approval | 1.6, 1.10 | todo |
| 2.2 | Scope module | 2.1 | todo |
| 2.3 | Job queue | 1.1 | todo |
| 2.4 | Scan records and states | 2.1, 2.3 | todo |
| 2.5 | Tool runner | 2.2 | todo |
| 2.6 | Asset addresses and services | 1.8 | todo |
| 2.7 | Host and port discovery | 2.4, 2.5, 2.6 | todo |
| 2.8 | Web, TLS and DNS discovery | 2.7 | todo |
| 2.9 | Cancel and recovery | 2.7 | todo |
| 2.10 | Discovery, target and scan pages | 2.8, 2.9 | todo |
| 3.1 | Vulnerability fields and fingerprint | 2.6 | todo |
| 3.2 | Saving findings | 2.4, 3.1 | todo |
| 3.3 | Own check framework | 2.5, 3.2 | todo |
| 3.4 | TLS, web and exposure checks | 2.8, 3.3 | todo |
| 3.5 | Nuclei | 2.8, 3.2 | todo |
| 3.6 | Crawling | 2.8, 3.3 | todo |
| 3.7 | Injection checks | 3.6 | todo |
| 3.8 | Triage, severity and deadlines | 1.9, 3.2 | todo |
| 3.9 | Rule packs | 3.4, 3.5 | todo |
| 3.10 | Detection measurements | 3.7, 3.9 | todo |
| 4.1 | Tasks | 1.3, 3.8 | todo |
| 4.2 | Task workflow and review | 4.1 | todo |
| 4.3 | My Work and Team Board | 4.2 | todo |
| 4.4 | Automatic retest | 3.3, 3.5, 4.2 | todo |
| 4.5 | Requests and decisions | 4.2 | todo |
| 4.6 | Reminders and escalation | 2.3, 4.2 | todo |
| 4.7 | Plans, grouping and fix guidance | 4.3 | todo |
| 5.1 | Trends and measures | 4.4 | todo |
| 5.2 | Schedules | 2.9 | todo |
| 5.3 | Known exploitation and EPSS | 3.9 | todo |
| 5.4 | Reports and scan comparison | 5.1 | todo |
| 5.5 | Version-based CVE matching | 3.9 | todo |
| 6.1 | Encrypted login details | 3.10 | todo |
| 6.2 | Signed-in web scans | 6.1 | todo |
| 6.3 | Browser-based crawling | 6.2 | todo |
| 6.4 | API scanning | 6.1 | todo |
| 6.5 | Callback server | 3.10 | todo |

## Details

| Phase | File |
|---|---|
| 1 Secure foundation | [phase-1.md](phase-1.md) |
| 2 Targets and discovery | [phase-2.md](phase-2.md) |
| 3 Vulnerability scanning | [phase-3.md](phase-3.md) |
| 4 Remediation | [phase-4.md](phase-4.md) |
| 5 Continuous management, 6 Advanced scanning | [phase-5-6.md](phase-5-6.md) |

Phases 5 and 6 are outlines. Detail them when phase 4 is finished, using what was learned.

## Infrastructure track

The installer, HTTPS, backups and separate containers come later and are described in [installation and operations](../../deployment/installation-and-operations.md). Until then, development uses a local PostgreSQL container, and the scanner worker runs as a local command. **The infrastructure track must be finished before the first public release with scanning**, because the scanner must be isolated from the website.

## Changing the plan

If a step turns out to be wrong or too large, change the plan in its own commit and explain why. Split a large step as 2.7a and 2.7b instead of renumbering.
