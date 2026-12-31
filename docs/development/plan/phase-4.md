# Phase 4: Remediation

Behaviour: [remediation management](../../modules/remediation.md) and rules REM-1 to REM-9.

## 4.1 Tasks

**Build:** `apps/remediation` with task, task-vulnerability link, checklist, comment and activity models. Move vulnerability assignment to tasks: a migration creates one task for each open, assigned vulnerability. Permission policy now uses tasks for "assigned".

**Tests:** REM-1 under parallel creation; migration keeps every assignment; nobody loses or gains access because of the migration, except as the permission table says.

## 4.2 Task workflow and review

**Build:** one `transition_task()` service with the states in the workflow diagram. Submit, return, approve, block and unblock. `Team.requires_review`, on by default.

**Tests:** every allowed and refused change; self-review refused, including for a leader and a Super Admin; blocked needs a reason; vulnerability status follows the task.

| Task becomes | Linked vulnerabilities become |
|---|---|
| `in_progress` | `in_progress` |
| `in_review` | `fixed` |
| `verifying` | `ready_for_retest` |
| Returned by the leader | `in_progress` |

## 4.3 My Work and Team Board

**Build:** both pages with MW and TB items, a task page, and the first page for each role. The board works without dragging.

**Tests:** permissions for each role; PRI-1 order; one person in two teams; keyboard use.

## 4.4 Automatic retest

**Build:** when a task starts verifying, run the original check for each linked vulnerability. Apply REM-4 and REM-5. Try an unreachable service again after 1, 6 and 24 hours, then tell the leader. Manual vulnerabilities go to a Security Team verification list.

**Tests:** all pass; some fail; unreachable; check removed from the rule pack; approval expired; retest finishing after the task was cancelled.

## 4.5 Requests and decisions

**Build:** extension, risk acceptance and false-positive requests, and the Requests page. Accepted risk reopens on its end date.

**Tests:** ACC-5 for every kind, in the service and in the database; a decided request cannot be decided again; original deadline kept.

## 4.6 Reminders and escalation

**Build:** periodic job for REM-6 to REM-8. Optional email through the organisation's server. User preferences for reminders; escalations cannot be turned off.

**Tests:** time zones and month ends; running the job twice sends once; an email failure does not lose the in-app message.

## 4.7 Plans, grouping and fix guidance

**Build:** plans with progress and remaining risk. Suggest one task for vulnerabilities with the same check and product. Fix steps by technology, plus the organisation's own instructions, which rule packs never overwrite.

**Tests:** suggestions never include vulnerabilities already in an open task; progress equals verified vulnerabilities / all, not closed tasks / all.

**Phase done when** the roadmap's phase 4 test with one leader and two engineers is recorded here with its result.
