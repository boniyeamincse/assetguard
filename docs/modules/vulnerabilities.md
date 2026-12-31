# Vulnerabilities

## In short

Vulnerabilities keeps every security problem, how serious it is, and whether it is really fixed.

## Who uses it

| Person | What they do |
|---|---|
| Security Team | Confirms problems, corrects severity, adds problems found by hand |
| Engineer | Reads the proof and the fix steps |
| Super Admin | Decides whether a risk may be accepted |

## Example

Three scans in a row find the same expired certificate. AssetGuard shows **one** vulnerability seen three times, not three. After the fix, a retest confirms it is gone. If it returns months later, the same record reopens with its history.

## Information it keeps

- **Vulnerability:** title, severity, location, status, deadline, first and last seen
- **Evidence:** proof from the scanner, and uploaded files
- **Comments and status history:** who did what, and when
- **Retest result:** passed, failed or could not check

## Pages

| Page | Purpose |
|---|---|
| Vulnerability list | `/vulnerabilities/`, with search and filters |
| Vulnerability detail | Proof, impact, how to fix, history |

## Rules

- [Vulnerability status](../product/rules.md#2-vulnerability-status): which changes are allowed
- [Severity and priority](../product/rules.md#3-severity-and-priority)
- [Deadlines](../product/rules.md#5-deadlines)
- Not seeing a problem in a scan does not close it; only a passed retest proves the fix

## Works with

- **[assets](assets.md):** where the problem is
- **[scans](scans.md):** where it was found
- **[remediation](remediation.md):** the work to fix it

## Progress

The workflow service locks each record before checking the status change and saving its history. Manual reports can wait ten days for automatic closure or go to retest. The activity log records changes and evidence downloads by vulnerability code. New deadlines use calendar days in the organisation time zone. Increasing severity can shorten a deadline. Lowering severity preserves it. Reopening saves the previous deadline in status history and starts a new period. New evidence uploads are checked against the configured limit (5 MB by default) and the expected file format. Files have random storage names. Removing evidence records who removed it and when. The file stays on disk and disappears from lists and downloads. Retest Pending shows only `ready_for_retest`. Open follows STA-4. Scanner results arrive in [phase 3](../development/plan/phase-3.md).
