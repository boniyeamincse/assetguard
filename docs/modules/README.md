# Modules

AssetGuard is divided into modules. Each has one job and its own page here. Every page has the same sections, so you always know where to look.

| Section | Tells you |
|---|---|
| In short | What the module does, in plain words |
| Who uses it | People and what they do |
| Example | A real situation |
| Information it keeps | The main data |
| Pages | What users see |
| Rules | Numbered rules it must follow |
| Works with | Connections to other modules |
| Progress | What exists and which steps build the rest |

Known problems in the current code are listed in [known defects](../development/known-defects.md).

## Ownership

A module changes only its own tables. Other modules call its services and selectors.

| Module | Owns | Exists | Main services |
|---|---|---|---|
| [accounts](accounts.md) | Users, roles, profile | Yes | create, update, reset password; save role |
| [teams](teams.md) | Teams, memberships, team roles | Yes | create, add members, change role, remove |
| [assets](assets.md) | Assets, addresses, services, risk score | Partly | create, merge, retire, record observation |
| [vulnerabilities](vulnerabilities.md) | Vulnerabilities, status, evidence, comments | Yes | transition, change severity, record finding |
| [audit](audit.md) | Audit entries | Yes | `record()` |
| [notifications](notifications.md) | In-app messages, optional email | Yes | `notify()` |
| [settings](settings.md) | Typed organisation settings, SLA days | Yes | get, update |
| [dashboard](dashboard.md) | Overview pages and daily snapshots | Basic | take snapshot |
| [reports](reports.md) | PDF and CSV output | Yes | build report |
| [targets](targets.md) | Targets, approval, exclusions | Yes | create, approve, revoke |
| [scans](scans.md) | Profiles, scans, stages, findings, schedules | Partly | request, cancel, finish stage |
| [remediation](remediation.md) | Plans, tasks, reviews, requests | No | assign, submit, review, decide |
| `core` | Permission policy, yearly counters, shared helpers | Yes | `can()`, `allowed()` |
| [scanner](scanner.md) | Engine; no tables or pages | Partly | run a scan |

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
