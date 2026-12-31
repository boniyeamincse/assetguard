# Database Design

Status: planned. Existing tables are extended, not replaced.

## Relationships

```mermaid
erDiagram
    TARGET ||--o{ TARGET_EXCLUSION : has
    TARGET ||--o{ SCAN : receives
    TARGET ||--o{ SCHEDULE : has
    TARGET }o--o{ ASSET : contains
    ASSET ||--o{ ASSET_ADDRESS : has
    ASSET_ADDRESS ||--o{ SERVICE : exposes
    ASSET ||--o{ VULNERABILITY : has
    SERVICE |o--o{ VULNERABILITY : on
    SCAN_PROFILE ||--o{ SCAN : configures
    SCAN ||--|{ SCAN_STAGE : runs
    SCAN ||--o{ FINDING : records
    VULNERABILITY ||--o{ FINDING : "is seen as"
    VULNERABILITY ||--o{ RETEST_RESULT : verified_by
    PLAN |o--o{ TASK : groups
    TASK }o--o{ VULNERABILITY : fixes
    TEAM ||--o{ TASK : owns
    TEAM ||--o{ TEAM_MEMBERSHIP : has
```

## New tables

### `targets_target` (built)
| Column | Notes |
|---|---|
| `kind` | `ip`, `cidr` or `domain` |
| `value` | Normalised, unique together with `kind` |
| `include_subdomains`, `include_resolved_ips` | Domain targets only; both off by default |
| `approval_status` | `pending`, `approved`, `rejected` or `revoked` |
| `requested_by` | Who added the target or last changed its scope; decides whether ACC-5a applies |
| `approved_by`, `approved_at`, `approval_expires_on` | Who permitted scanning, and the last day it is valid |
| `permission_note` | Why the organisation may scan this target |
| `decision_note` | Written confirmation, or the reason for rejecting or withdrawing |
| `allow_injection_tests` | Off by default |
| `max_requests_per_second` | 1 to 100, 10 by default |
| `scan_window_start`, `scan_window_end` | Both empty for any time. The end may be on the next day |
| `created_by`, `created_at`, `updated_at` | |

### `targets_exclusion` (built)
`target`, `kind` (`ip`, `cidr`, `domain` or `path`), `value` and `reason`. Unique on `target`, `value`. Exclusions always win over the scope.

### `assets_address`
(built) `asset`, `kind` (`ip` or `hostname`), `value`, `identifies`, `is_current`, `first_seen`, `last_seen`. Unique on `asset`, `value`. A scan that finds an address with `identifies` updates its asset; only one asset can have that for a value, and a merged asset has several. The times are empty for an address a person entered that no scan has seen.

### `assets_service`
(built) `address`, `port`, `protocol`, `name`, `product`, `version`, `title`, `technologies`, `certificate` (subject, issuer, names, dates, TLS version), `is_open`, `first_seen`, `last_seen`. Unique on `address`, `port`, `protocol`. The asset is the one that has the address.

### `scans_profile` (built)
`name`, `kind` (`discovery`, `quick`, `full` or `web`; decides the stages), `settings` (only known names and values), `is_builtin`.

### `scans_scan` (built)
| Column | Notes |
|---|---|
| `target`, `profile` | Only one waiting or running scan for each pair |
| `status` | See [scan states](platform.md#scan-states) |
| `status_note` | Why it was cancelled, is partial or failed |
| `scope_snapshot`, `settings_snapshot` | What was approved and chosen. Narrowed at the start if something was forbidden meanwhile |
| `resolved_addresses` | What the names in the target pointed to. Other scans wait if they would contact the same address |
| `tool_versions` | For example `{"naabu": "2.8.0"}` |
| `requested_by`, `queued_at`, `started_at`, `finished_at` | A finished scan always has `finished_at` |
| `cancel_requested_at` | |
| `heartbeat_at` | When the scanner last reported that it works on this scan |
| `run_number` | Counts the starts. A scanner with an older number may no longer change the scan |
| `recoveries` | How often the scan was continued because its scanner had stopped |
| `checkpoint` | How far an unfinished scan came. Empty when it ends |

Added by the steps that use them: `rule_pack_version` (3.1), `asset` and `kind` (`scan` or `retest`), `schedule` (5.2).

### `scans_stage` (built)
`scan`, `name`, `position`, `status`, `done` and `total` ("12 of 40 hosts"), `started_at`, `finished_at`, `error_summary`. Unique on `scan`, `name`.

### `scans_finding` (built, filled from step 3.2)
| Column | Notes |
|---|---|
| `scan`, `vulnerability` | Unique together |
| `check_id`, `severity`, `confidence` | As reported in this scan |
| `location`, `parameter` | |
| `request`, `response_excerpt` | Shortened, with secrets removed |
| `observed_at` | |

### `scans_schedule`
`target`, `profile`, `frequency`, `next_run_at`, `is_enabled`, `created_by`.

### `remediation_plan`
`title`, `goal`, `owner`, `status` (`draft`, `active`, `completed` or `cancelled`), `start_date`, `due_date`, `created_by`.

### `remediation_task`
| Column | Notes |
|---|---|
| `plan` | Optional |
| `title`, `instructions`, `priority` | |
| `team`, `assignee` | The assignee must be a member of the team |
| `status` | `todo`, `in_progress`, `blocked`, `in_review`, `verifying`, `done` or `cancelled` |
| `due_date`, `original_due_date` | The original is kept after an extension |
| `blocked_reason`, `fix_note`, `change_reference` | |
| `reviewed_by`, `reviewed_at`, `completed_at` | |

### `remediation_task_vulnerability`
`task`, `vulnerability`, `is_active`, `result`. A partial unique constraint on `vulnerability` where `is_active` is true allows only one open task for each vulnerability.

### `remediation_checklist_item`, `remediation_comment`, `remediation_activity`
Task steps, discussion, and an append-only history of every change.

### `remediation_request`
`kind` (`extension`, `risk_acceptance` or `false_positive`), `task`, `vulnerability`, `reason`, `requested_until`, `requested_by`, `status`, `decided_by`, `decided_at`, `decision_note`. A database check prevents `decided_by` from being `requested_by`.

### `dashboard_dailysnapshot` (built)
`date`, `team` (empty for the whole organization), `severity`, `open_count`, `overdue_count`, `new_count`, `verified_count`, `accepted_count`. Unique on `date`, `team`, `severity`. Rows of a deleted team are kept.

### `procrastinate_*` (built)
Queued and running jobs, their events, planned runs and active workers. They belong to the job queue library and its migrations; use `core/jobs.py` and never write to them. Finished jobs are removed and failed ones are kept.

## Changes to existing tables

### `accounts_role` (built)
| Column | Notes |
|---|---|
| `code` | Primary key, never changes. `accounts_user.role` and `teams_membership.role_id` point to it |
| `name` | Unique, ignoring case |
| `kind` | `account` or `team` |
| `scope` | `all` or `own`; used by account roles only |
| `permissions` | JSON list of codes, checked against the catalog when saved |
| `is_system` | Built in |

### `teams_membership` (built)
`team`, `user`, `role_id` and `joined_at` (empty for members from before this table). Unique on `team`, `user`. It replaced the plain member list.

### `teams_team`
Add `requires_review`, on by default, in phase 4.

### `assets_asset`
| Change | Reason |
|---|---|
| `origin` (`manual` or `discovered`), `first_seen`, `last_seen` added in 2.6 | Inventory history |
| `merged_into` added in 2.6, empty unless merged | Shows where the records of a merged asset went |

Step 2.6 copied `server_ip` and `domain` into `assets_address`. The asset form still uses the two columns; they are removed in a later release.

### `vulnerabilities_vulnerability`
| Change | Reason |
|---|---|
| `source` (`manual` or `scanner`) added in 1.5. Add `check_id`, `confidence` | Origin and certainty |
| Add `fingerprint`, `fingerprint_version`; fingerprint unique when set | Prevent duplicates |
| Add `service`, optional | Where the problem is |
| Add `cwe_id`, `cve_ids`, `cvss_vector`, `cvss_version` | Standards |
| Add `is_known_exploited`, `epss_score` | Prioritisation |
| Add `scanner_severity`, `severity_reason` | Keep the original severity when a user changes it |
| `risk_accepted_until` added in 1.5 | Accepted risk must be reviewed |
| Add `first_seen`, `last_seen`, `last_checked` | History |
| Move `assigned_to` and `assigned_team` to a task | One place for assignment. The migration creates a task for each open, assigned vulnerability; the old columns are removed in a later release |
| Lengthen `affected_url` to 2,000 characters | Real URLs exceed the current 200 |
| `asset` changed from cascade to protect in 2.6 | Deleting an asset must not erase its vulnerabilities; assets are retired instead |

### `vulnerabilities_vulnerabilitystatushistory`
Step 1.9 adds nullable `previous_due_date` on reopening. The latest reopening time starts the current SLA period. Before the first reopening the period starts at vulnerability creation.

### `vulnerabilities_retestresult`
Add `scan` and the result `inconclusive`.

## Identity rules

- An IP target creates one asset for each live address. A domain target creates one asset for each hostname.
- IP addresses use their standard form. Hostnames are lower case, without a trailing dot, in IDNA form.
- A hostname and an IP address stay separate assets even if one resolves to the other, because many sites can share an address. A user can merge them.
- An address reassigned by DHCP can make two machines look like one asset. The first releases accept this limit and show address history.

## Integrity

- Saving uses database constraints with insert-or-update, not a check followed by an insert, so parallel scans cannot create duplicates.
- Asset and vulnerability codes use one locked row in `core_yearlycounter` per prefix and UTC year. On first use, the counter starts from the highest existing numeric suffix for that prefix and year. Numbers use at least four digits, for example `AST-2026-0001`.
- Index vulnerabilities on status with severity, asset with status, and last seen; index findings on scan; index services on address.

## Retention

| Data | Default |
|---|---|
| Assets, vulnerabilities, status history | Kept |
| Findings with request and response | 180 days, then evidence is removed; the latest evidence for each open vulnerability is kept |
| Tool logs | 30 days |
| Audit log | At least 1 year |

A Super Admin can change these periods.
