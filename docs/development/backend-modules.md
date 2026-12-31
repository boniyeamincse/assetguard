# Backend Modules

What each module owns, its current state, and its known defects. Reviewed 31 December 2026 against the code; the defects marked "tested" were reproduced with a test.

## Ownership

A module changes only its own tables. Other modules call its services and selectors.

| Module | Owns | Exists | Main services |
|---|---|---|---|
| `accounts` | Users, roles, profile | Yes | create, activate, deactivate |
| `teams` | Teams, memberships, leaders | Yes | add, remove, set leader |
| `assets` | Assets, addresses, services, risk score | Partly | create, merge, retire, record observation |
| `vulnerabilities` | Vulnerabilities, status, evidence, comments | Yes | transition, change severity, record finding |
| `audit` | Audit entries | Page only | `record()` |
| `notifications` | In-app messages, optional email | Yes | `notify()` |
| `settings` | Typed organisation settings, SLA days | Partly | get, update |
| `dashboard` | Overview pages and daily snapshots | Basic | take snapshot |
| `reports` | PDF and CSV output | Yes | build report |
| `targets` | Targets, approval, exclusions | No | create, approve, revoke |
| `scans` | Profiles, scans, stages, findings, schedules | No | request, cancel, finish stage |
| `remediation` | Plans, tasks, reviews, requests | No | assign, submit, review, decide |
| `core` | Permission policy, shared helpers | Partly | `can()` |
| `scanner` | Engine; no tables or pages | No | run a scan |

## Allowed dependencies

```
accounts <- teams <- assets <- vulnerabilities <- remediation
                       ^              ^
                    targets  <-----  scans  <-  scanner
```

- An arrow points to the module being used. A module may also use anything further along the same arrows.
- `core`, `audit`, `notifications` and `settings` may be used by every app. They must not import the apps that use them.
- `dashboard` and `reports` may read any selector. Nothing imports them.
- `apps` never import `scanner`.
- When a lower module must trigger work in a higher one, the higher module registers a handler. Example: `vulnerabilities` announces "verified", and `remediation` closes the task.

## Known defects

| # | Module | Defect | Fixed in step |
|---|---|---|---|
| 1 | assets, vulnerabilities, reports | Any signed-in user can view and change everything, including deleting assets (tested) | 1.4 |
| 2 | accounts | A user can set their profile email to another person's; that person then gets a server error when signing in by email (tested) | 1.2 |
| 3 | accounts | A user whose `status` is `inactive` can still sign in, because only `is_active` is checked (tested) | 1.2 |
| 4 | vulnerabilities, accounts, teams, notifications | Close, reopen, start progress, delete evidence, activate, deactivate, remove member and notification actions change data on GET | 1.5 |
| 5 | vulnerabilities | Any text is accepted as a status (tested) | 1.5 |
| 6 | audit | Nothing writes to the log, and the page fails with a server error for other roles (tested) | 1.6 |
| 7 | vulnerabilities | Evidence files have no type or size check, and are not served in production | 1.7 |
| 8 | vulnerabilities | "Retest Pending" in the menu shows every vulnerability, because its filter is not implemented (tested) | 1.8 |
| 9 | vulnerabilities | A critical vulnerability added from an asset page notifies nobody (tested) | 1.8 |
| 10 | vulnerabilities | The "open" filter leaves out `triaged` | 1.8 |
| 11 | dashboard | "Top Risky Assets" shows the five newest assets, not the riskiest | 1.10 |
| 12 | dashboard | States that all actions are logged, which is not true | 1.10 |
| 13 | all lists | No query uses `select_related` or `prefetch_related`; the asset list ran 49 queries for 11 assets (tested) | 1.8 |
| 14 | teams | Add and remove member fail with a server error when signed out (tested) | 1.4 |
| 15 | accounts, teams | "Deleted successfully" is never shown, because Django 4 and later do not call the overridden `delete()` on POST (tested for users) | 1.8 |
| 16 | settings | Security and notification options are saved but have no effect; Platform and General edit the same values | 1.9 |
| 17 | reports | The two PDF views repeat most of their code; CSV cells are not protected against formulas | 1.8 |
| 18 | assets, vulnerabilities | Yearly codes can clash when two records are created at once | 1.8 |

## Module structure

```
apps/<module>/
├── models/      one file per main model
├── services/    all changes to data
├── selectors/   all shared reads
├── views/       HTTP only
├── forms.py  urls.py  admin.py  apps.py
├── migrations/
└── tests/       test_services.py  test_views.py  test_permissions.py
```

Small modules may use single files instead of folders. [Building backend modules](../../.agents/skills/building-backend-modules/SKILL.md) shows the code pattern.
