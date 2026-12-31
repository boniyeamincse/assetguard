# Scans

## In short

Scans lets people start, follow and stop scans, and keeps the result of each one.

## Who uses it

| Person | What they do |
|---|---|
| Security Team | Starts, follows and cancels scans, sets schedules |
| Super Admin | The same, and can stop all scans |

## Example

Karim starts a Full scan of an approved network. The page shows "Checking services, 12 of 40 hosts". One stage fails, so the scan ends as **partial** and says which stage failed. It never looks complete when it is not.

## Information it keeps

- **Scan:** target, profile, state, who started it, and the exact settings used
- **Stage:** progress and errors of each part
- **Finding:** one problem seen in this scan
- **Schedule:** when to scan again

## Pages

| Page | Purpose |
|---|---|
| Scan list | Running and finished scans |
| New scan | Choose a target and profile, check the scope, start |
| Scan detail | Progress, results, comparison with the previous scan |
| Discovery | New, changed and missing assets |

## Rules

- [Scanning](../product/rules.md#7-scanning)
- [Scan states](../architecture/platform.md#scan-states)
- [Profiles](../architecture/scanner-engine.md#profiles)
- The same target and profile can wait or run only once at a time
- Outside the scan times of the target, a scan waits until they begin. A running scan pauses when they end
- A scan whose scanner stopped, for example because the machine was restarted, continues by itself

## Works with

- **[targets](targets.md):** gives permission and scope
- **[scanner](scanner.md):** does the actual scanning
- **[assets](assets.md):** receives what was discovered
- **[vulnerabilities](vulnerabilities.md):** receives the problems found

## Progress

Records, states, permissions, request and cancel were built in step 2.4. A Discovery scan works since step 2.8. Cancelling during a stage, pausing outside the scan times and continuing after a crash were built in step 2.9. There are no pages to start a scan yet. Next: step 2.10 in [phase 2](../development/plan/phase-2.md); schedules in step 5.2 in [phases 5 and 6](../development/plan/phase-5-6.md).

For developers: people's actions are in `services/requests.py`, the scanner's reports in `services/progress.py`, continuing stopped scans in `services/recovery.py`, and `services/states.py` is the only place that changes a status. Lock the target before its scans.
