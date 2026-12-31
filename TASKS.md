# Tasks

Where AssetGuard development is now. This is the only record of progress.

<!-- progress:start -->
**Next: 1.10 Offline interface and first overview**

10 of 48 steps done.

| Phase | Done |
|---|---|
| 1. Secure foundation | 10 of 11 |
| 2. Targets and discovery | 0 of 10 |
| 3. Vulnerability scanning | 0 of 10 |
| 4. Remediation | 0 of 7 |
| 5. Continuous management | 0 of 5 |
| 6. Advanced web and API scanning | 0 of 5 |
<!-- progress:end -->

| Status | Meaning |
|---|---|
| `todo` | Not started |
| `doing` | Being built now. Only one step at a time |
| `done` | Built, tested and committed |
| `blocked` | Waiting for a decision; the reason is in the step's details |

After changing a status below, run `make progress` in `backend/` to update the summary above. AI agents start with [AGENTS.md](AGENTS.md); the latest work is in [AI_LOG.md](AI_LOG.md).

## Phase 1: Secure foundation

[Details](docs/development/plan/phase-1.md)

| Step | Title | Needs | Status |
|---|---|---|---|
| 1.1 | PostgreSQL for development and tests | - | done |
| 1.2 | Account safety | 1.1 | done |
| 1.2a | Account management and responsive user list | 1.2 | done |
| 1.3 | Roles, permissions and team members | 1.1 | done |
| 1.4 | Permissions on every page | 1.2, 1.3 | done |
| 1.5 | Safe actions and status rules | 1.4 | done |
| 1.6 | Audit log | 1.4 | done |
| 1.7 | Evidence files | 1.4, 1.6 | done |
| 1.8 | Known defects and query limits | 1.5 | done |
| 1.9 | Working settings and SLA days | 1.6 | done |
| 1.10 | Offline interface and first overview | 1.8, 1.9 | todo |

## Phase 2: Targets and discovery

[Details](docs/development/plan/phase-2.md)

| Step | Title | Needs | Status |
|---|---|---|---|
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

## Phase 3: Vulnerability scanning

[Details](docs/development/plan/phase-3.md)

| Step | Title | Needs | Status |
|---|---|---|---|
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

## Phase 4: Remediation

[Details](docs/development/plan/phase-4.md)

| Step | Title | Needs | Status |
|---|---|---|---|
| 4.1 | Tasks | 1.3, 3.8 | todo |
| 4.2 | Task workflow and review | 4.1 | todo |
| 4.3 | My Work and Team Board | 4.2 | todo |
| 4.4 | Automatic retest | 3.3, 3.5, 4.2 | todo |
| 4.5 | Requests and decisions | 4.2 | todo |
| 4.6 | Reminders and escalation | 2.3, 4.2 | todo |
| 4.7 | Plans, grouping and fix guidance | 4.3 | todo |

## Phase 5: Continuous management

[Details](docs/development/plan/phase-5-6.md)

| Step | Title | Needs | Status |
|---|---|---|---|
| 5.1 | Trends and measures | 4.4 | todo |
| 5.2 | Schedules | 2.9 | todo |
| 5.3 | Known exploitation and EPSS | 3.9 | todo |
| 5.4 | Reports and scan comparison | 5.1 | todo |
| 5.5 | Version-based CVE matching | 3.9 | todo |

## Phase 6: Advanced web and API scanning

[Details](docs/development/plan/phase-5-6.md)

| Step | Title | Needs | Status |
|---|---|---|---|
| 6.1 | Encrypted login details | 3.10 | todo |
| 6.2 | Signed-in web scans | 6.1 | todo |
| 6.3 | Browser-based crawling | 6.2 | todo |
| 6.4 | API scanning | 6.1 | todo |
| 6.5 | Callback server | 3.10 | todo |

## Infrastructure

Installer, HTTPS, backups and separate containers come after the backend. They must be finished before the first public release with scanning. [Details](docs/deployment/installation-and-operations.md)
