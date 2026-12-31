# Business Rules

The single source for how AssetGuard behaves. Code and tests refer to rules by number. To change behaviour, change the rule here first.

## 1. Access rules

| Rule | Text |
|---|---|
| ACC-1 | Every page, action and download checks permission on the server |
| ACC-2 | The [permission table](../security/scanner-security.md#permissions) decides who may do what |
| ACC-3 | A record the user may not see returns 404. A visible record with a forbidden action returns 403 |
| ACC-4 | Lists, counts, charts, search and reports include only records the user may see |
| ACC-5 | Nobody decides their own remediation request or reviews their own fix, whatever their role |
| ACC-5a | A Super Admin may approve a target they added, after confirming in writing that scanning is permitted. This lets an organisation with one administrator use AssetGuard |
| ACC-6 | Data changes only through POST |
| ACC-7 | Only active users can sign in; deactivation ends their sessions |
| ACC-8 | Nobody gives, changes or takes away a role with more access than they have. The same applies to managing the account of someone with such a role |
| ACC-9 | Only a Super Admin manages Super Admins. The Super Admin role cannot be changed, and at least one active Super Admin must remain |
| ACC-10 | A team role counts only for the records of that team, and only while the team is active |

### Permission codes

Code uses these names. The ones checked today are in `backend/core/permissions/catalog.py`, and roles can be built from them:

| Area | Codes | In team roles |
|---|---|---|
| Assets | `assets.view`, `assets.edit` | Yes |
| Assets | `assets.add`, `assets.retire` (deletes, until retiring is built) | No |
| Vulnerabilities | `vulnerabilities.view`, `.view_evidence`, `.manage_evidence`, `.report`, `.triage`, `.change_severity`, `.assign`, `.work`, `.retest`, `.reopen`, `.comment` | Yes |
| Vulnerabilities | `vulnerabilities.accept_risk` | No |
| Reports | `reports.create` | Yes |
| Teams | `teams.view`, `teams.manage` | Yes |
| Teams | `teams.create`, `teams.delete` | No |
| Administration | `users.manage`, `roles.manage`, `settings.manage`, `audit.view` (Super Admin only) | No |

A role with any permission in an area can also view that area. A permission joins the catalog in the same step that enforces it. Still to come:

| Area | Codes |
|---|---|
| Targets | `targets.add`, `targets.approve` |
| Scans | `scans.run`, `scans.view` |
| Remediation | `plans.manage`, `plans.view`, `tasks.assign`, `tasks.work`, `tasks.review` |
| Requests | `requests.extension`, `requests.false_positive`, `requests.risk_acceptance`, `requests.decide`, `requests.decide_risk` |

`scans.view` follows `scans.run`.

## 2. Vulnerability status

| From | Allowed next status |
|---|---|
| `new` | `triaged`, `assigned`, `rejected`, `risk_accepted` |
| `triaged` | `assigned`, `rejected`, `risk_accepted` |
| `assigned` | `in_progress`, `triaged`, `rejected`, `risk_accepted` |
| `in_progress` | `assigned`, `fixed`, `rejected`, `risk_accepted` |
| `fixed` | `ready_for_retest`, `in_progress`, `waiting_for_auto_close` (STA-5) |
| `ready_for_retest` | `retesting`, `in_progress` |
| `retesting` | `verified_fixed`, `reopened`, `ready_for_retest` |
| `verified_fixed` | `closed`, `reopened` |
| `waiting_for_auto_close` | `auto_closed`, `reopened` |
| `reopened` | `assigned`, `in_progress`, `rejected`, `risk_accepted` |
| `closed`, `auto_closed`, `rejected`, `risk_accepted` | `reopened` |

| Rule | Text |
|---|---|
| STA-1 | Any other change is refused. All changes go through one service function |
| STA-2 | Each change stores the old status, new status, user or "system", time and reason |
| STA-3 | A reason is required for `rejected`, `risk_accepted` and `reopened` by a user |
| STA-4 | **Open** means `new`, `triaged`, `assigned`, `in_progress`, `fixed`, `ready_for_retest`, `retesting` and `reopened`. All counts use this one definition |
| STA-5 | `waiting_for_auto_close` is only for manually reported vulnerabilities, and lasts 10 days |
| STA-6 | `verified_fixed` for a scanner-found vulnerability needs a passed retest, or a reason from the Security Team |
| STA-7 | Not seeing a vulnerability in a scan never closes it |
| STA-8 | Seeing a fixed or closed vulnerability again reopens it |
| STA-9 | Accepted risk has an end date, at most 1 year away. It reopens on that date |

STA-4 changes today's code, which leaves out `fixed`, `ready_for_retest` and `retesting`: a fix is not proven until it is verified.

## 3. Severity and priority

| Severity | CVSS | Meaning |
|---|---|---|
| Critical | 9.0-10.0 | Full compromise likely, with little effort |
| High | 7.0-8.9 | Serious damage or data loss likely |
| Medium | 4.0-6.9 | Real damage under some conditions |
| Low | 0.1-3.9 | Limited effect |
| Informational | 0.0 | Useful to know; no direct risk |

| Rule | Text |
|---|---|
| SEV-1 | With a CVSS score, severity comes from the table. Without one, the check's own severity is used |
| SEV-2 | A user's severity change needs a reason, keeps the original, and is not overwritten by later scans |
| SEV-3 | Severity (impact) and confidence (certainty) are always shown separately |
| PRI-1 | Work is ordered by: known exploited, severity, asset criticality, EPSS, then due date. The page shows why an item is high |

## 4. Asset risk

| Rule | Text |
|---|---|
| RSK-1 | Score = open critical x 10 + high x 7 + medium x 4 + low x 2 + informational x 1 |
| RSK-2 | 0-10 Low, 11-30 Medium, 31-60 High, 61 or more Critical |
| RSK-3 | Accepted and rejected vulnerabilities do not count. Accepted risk is shown beside the score |
| RSK-4 | Potential (unconfirmed) findings are shown but do not count until confirmed |
| RSK-5 | Never call an asset "safe". With no findings, show "No open vulnerabilities" and the last scan date, or "Not scanned" |

## 5. Deadlines

| Severity | Default days |
|---|---|
| Critical | 2 |
| High | 7 |
| Medium | 15 |
| Low | 30 |
| Informational | None |

| Rule | Text |
|---|---|
| SLA-1 | The deadline is counted in calendar days from the first time the vulnerability was seen |
| SLA-2 | A Super Admin can change the days. Existing deadlines do not change |
| SLA-3 | Raising the severity can bring the deadline forward. Lowering it never extends the deadline automatically |
| SLA-4 | Reopening starts a new deadline and keeps the earlier one in history |
| SLA-5 | Overdue means open and past the deadline |
| SLA-6 | Only an approved request extends a deadline; the original is kept and reported |

## 6. Remediation

Task states and separation of duties are in [remediation management](../modules/remediation.md#workflow).

| Rule | Text |
|---|---|
| REM-1 | A vulnerability has at most one open task |
| REM-2 | A leader assigns only active members of their own team |
| REM-3 | A task's deadline is the earliest deadline of its vulnerabilities |
| REM-4 | A task is done only when every linked vulnerability is verified |
| REM-5 | A failed retest returns the task to `in_progress` with the remaining vulnerabilities |
| REM-6 | Engineer reminders: 3 days and 1 day before, and when overdue |
| REM-7 | Escalation: leader when overdue; Security Team after 3 more days, or 1 for critical |
| REM-8 | The same reminder is sent once |
| REM-9 | Deactivating a user returns their open tasks to the team |

## 7. Scanning

| Rule | Text |
|---|---|
| SCN-1 | Only approved targets are scanned; approval is checked when queued and when started |
| SCN-2 | Exclusions always win. The fixed deny list cannot be turned off |
| SCN-3 | One scan at a time for each host |
| SCN-4 | A scan with a failed or skipped stage is `partial`, never `completed` |
| SCN-5 | Injection tests run only on targets that allow them |
| SCN-6 | The same problem on the same asset is one vulnerability, identified by its [fingerprint](../architecture/scanner-engine.md#from-finding-to-vulnerability) |

## 8. Detection rules

Own checks are numbered `AG-<area>-<number>`. Numbers are permanent and never reused. The first set:

| ID | Detects | Severity | CWE |
|---|---|---|---|
| AG-TLS-0001 | Expired certificate | Medium | 298 |
| AG-TLS-0002 | Certificate does not match the hostname | Medium | 297 |
| AG-TLS-0003 | TLS 1.0 or 1.1 accepted | Medium | 327 |
| AG-TLS-0004 | Sign-in page without HTTPS | High | 319 |
| AG-WEB-0001 | Content-Security-Policy missing | Informational | 693 |
| AG-WEB-0002 | Page can be framed by other sites | Low | 1021 |
| AG-WEB-0003 | Session cookie without `Secure` | Medium | 614 |
| AG-WEB-0004 | Session cookie without `HttpOnly` | Low | 1004 |
| AG-WEB-0005 | HSTS missing on an HTTPS site | Low | 319 |
| AG-WEB-0006 | CORS trusts any origin with credentials | High | 942 |
| AG-WEB-0007 | Open redirect | Medium | 601 |
| AG-EXP-0001 | Directory listing | Low | 548 |
| AG-EXP-0002 | Version control folder readable | High | 527 |
| AG-EXP-0003 | Environment or backup file readable | High | 530 |
| AG-EXP-0004 | Debug page or stack trace shown | Medium | 209 |
| AG-SVC-0001 | Database reachable without a password | Critical | 306 |
| AG-SVC-0002 | Remote access without encryption, such as Telnet | High | 319 |
| AG-INJ-0001 | Reflected cross-site scripting | High | 79 |
| AG-INJ-0002 | SQL injection, error-based | Critical | 89 |
| AG-INJ-0003 | SQL injection, boolean-based | Critical | 89 |

Severities are defaults. The author of each check confirms its CWE and severity against current CWE and CVSS guidance before release.

## 9. Audit

| Rule | Text |
|---|---|
| AUD-1 | Every action listed in the [audit section](../security/scanner-security.md#audit-log) writes one entry in the same transaction as the change |
| AUD-2 | Entries never contain passwords, tokens, cookies or evidence content |
| AUD-3 | The application cannot edit or delete entries. Retention removes only entries past the configured age |
