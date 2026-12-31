# Remediation

## In short

Finding a vulnerability has no value until it is fixed. This module turns vulnerabilities into planned work that a team leader can assign, engineers can complete, and AssetGuard can verify. No Jira or other project tool is needed.

## Who uses it

| Person | What they do here |
|---|---|
| Security Team | Confirm vulnerabilities, create plans, hand work to a team |
| Team leader | Split work among members, set dates, balance workload, review fixes |
| Software engineer | See their tasks, follow the fix steps, record what was changed, submit it |
| Project Owner | Follow progress on their assets |
| Management Viewer | Follow plans, deadlines and overall risk |

**Team leader** is a position within a team, not a sixth role. One person can lead one team and be a member of another. A team can have more than one leader, so work continues when one is away.

## Example

Twelve servers run the same outdated program. Instead of twelve jobs, the Security Team creates one task, "Upgrade nginx on 12 servers". The team leader gives it to Rina. After her fix, the retest passes on 11 servers; the task returns to her showing only the last one.

## Information it keeps

| Item | Meaning | Example |
|---|---|---|
| Vulnerability | The problem | Outdated nginx on `10.0.0.5` |
| Task | One piece of work for one team | Upgrade nginx on 12 servers; fixes 12 vulnerabilities |
| Plan | A goal with a deadline, made of tasks | Remove all critical issues from payment systems by 31 March |

- A task can fix many vulnerabilities. A vulnerability belongs to at most one open task, so two people never fix the same problem unknowingly.
- A task can exist without a plan. Assigning a single vulnerability creates a task for it.
- The task holds the assignment and work progress. The vulnerability holds the security status. Neither is entered twice.

## Workflow

```mermaid
stateDiagram-v2
    [*] --> todo
    todo --> in_progress: engineer starts
    in_progress --> blocked: needs help
    blocked --> in_progress
    in_progress --> in_review: engineer submits
    in_review --> in_progress: leader returns it
    in_review --> verifying: leader approves
    verifying --> done: every retest passes
    verifying --> in_progress: a retest fails
    todo --> cancelled
    in_progress --> cancelled
```

1. **Triage:** the Security Team confirms a vulnerability and its severity.
2. **Plan:** they create a task or plan and choose a team. AssetGuard suggests grouping vulnerabilities that share the same fix.
3. **Assign:** the team leader chooses an engineer and may set an earlier date.
4. **Fix:** the engineer follows the steps, ticks the checklist and records the change.
5. **Review:** the leader approves or returns it with a comment. A team can turn this step off.
6. **Verify:** AssetGuard retests every linked vulnerability. Manually reported ones are checked by the Security Team.
7. **Close:** the task is done only when all linked vulnerabilities are verified. If some fail, the task returns with only those listed as remaining.

Nobody can mark a scanner-found vulnerability as verified by hand without a recorded reason. If a retest cannot reach the service, the task stays in `verifying` and shows why.

## Rules

Numbered rules are in [Remediation](../product/rules.md#6-remediation).

| Rule | Behaviour |
|---|---|
| Due date | Set from severity by the SLA. A task takes the earliest due date of its vulnerabilities |
| Extension | The engineer or leader requests it with a reason; the Security Team decides. The original date is kept |
| Risk acceptance | The leader or Security Team requests it with a reason and end date; a Super Admin decides |
| False positive | The engineer reports it with a reason; the Security Team decides |
| Blocked | Needs a reason; the leader is notified |
| Self-approval | Nobody approves their own fix, extension or risk request. If a leader did the work, another leader or the Security Team reviews it |
| Reassignment | A leader can assign only members of their own team. Moving a task to another team is done by the Security Team |
| Person leaves | Their open tasks return to the team leader when the account is deactivated |

### Reminders and escalation

| When | Who is told |
|---|---|
| Assigned, returned or commented on | Engineer |
| 3 days and 1 day before the due date | Engineer |
| Overdue | Engineer and team leader |
| Overdue by 3 days, or 1 day for critical | Security Team as well |

The days are configurable. Notifications appear in the application. Email is optional and uses the organisation's own mail server.

## Pages

| Page | For | Contents |
|---|---|---|
| My Work | Engineers | Own tasks by due date, next step, returned items |
| Team Board | Leaders | Columns by status, unassigned work, workload per member, overdue and blocked items |
| Plans | Security, leaders | Goal, progress, remaining risk, tasks at risk of missing the date |
| Task | Everyone involved | Affected assets, evidence, fix steps, checklist, comments, history, retest results |
| Requests | Deciders | Extensions, risk acceptance and false-positive reports waiting for a decision |

The board also works by keyboard and has a list view; dragging is never the only way to change status.

## Fix guidance

Each of AssetGuard's own checks includes what is wrong, why it matters, numbered fix steps, how to confirm the fix, and references. Steps can differ by technology, such as nginx or Apache. The Security Team can add the organisation's own instructions, which rule updates never overwrite.

Bundled community templates sometimes have little guidance. Where none exists, the page says so rather than showing invented advice.

An engineer can record a commit, version or change number as text. AssetGuard does not connect to the code repository.

## Works with

- **[vulnerabilities](vulnerabilities.md):** the problems a task fixes
- **[teams](teams.md):** who may receive and assign work
- **[scans](scans.md):** runs the retest
- **[notifications](notifications.md):** reminders and escalation

## Measures

- Open work by severity, team and age
- Share fixed within the SLA
- Median time from discovery to verified fix
- Share of fixes that failed the retest or came back later
- Accepted risks and their end dates

Workload per person is shown to their team leaders to balance work. Reports do not rank individuals, because that encourages choosing easy tasks and hiding problems.

## Deliberately left out

General project management, such as sprints, story points, time tracking and custom workflows, is not planned. Every feature here must help a vulnerability get fixed.

## Progress

Not built. [phase 4](../development/plan/phase-4.md) describes every step. Today, a vulnerability can only be assigned to a user or team.
