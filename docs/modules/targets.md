# Targets

## In short

Targets is the list of addresses AssetGuard is allowed to scan. Nothing is scanned without an approved target.

## Who uses it

| Person | What they do |
|---|---|
| Security Team | Adds targets and explains why scanning is permitted |
| Super Admin | Approves, rejects or withdraws permission |

## Example

Karim adds `10.0.0.0/24` and excludes the printer at `10.0.0.9`. A Super Admin approves it. Scans now cover the network but never contact the printer. If Karim later widens the range, it needs approval again.

## Information it keeps

- **Target:** an IP address, a range or a domain, with speed limit and allowed hours
- **Approval:** who permitted scanning, why, and until when
- **Exclusion:** addresses that must never be contacted

## Pages

| Page | Purpose |
|---|---|
| Target list | Add one or import many |
| Target detail | Scope, approval, scan history |
| Import | Many targets from a CSV file. If one line is wrong, nothing is saved |
| Waiting for Approval | The target list, limited to targets waiting for a Super Admin |

## Rules

- [Scanning](../product/rules.md#7-scanning)
- ACC-5a: a Super Admin approving their own target must confirm permission in writing. See [Access rules](../product/rules.md#1-access-rules)
- [Permission to scan](../security/scanner-security.md#permission-to-scan)

- The largest range is `/16` for IPv4 and `/112` for IPv6. Loopback, link-local and multicast addresses are refused
- Different spellings of one address are one target. `10.0.0.7/24` is saved as `10.0.0.0/24`
- A target returns to "Waiting for approval" when its address, reason, included names or injection tests change, or when an exclusion is removed. Adding an exclusion, the speed and the scan times do not need approval
- An approval may have a last day. After it, someone asks for approval again
- Targets are not deleted, so that it stays clear what could be scanned and who allowed it

## Works with

- **[scans](scans.md):** checks approval before and at the start of each scan
- **[scanner](scanner.md):** uses the scope for every request
- **[audit](audit.md):** records every approval

## Progress

Targets, approval, exclusions and import were built in step 2.1. `scope_snapshot()` gives the scanner its scope (step 2.2 in [phase 2](../development/plan/phase-2.md)). Tables: [database design](../architecture/database.md).
