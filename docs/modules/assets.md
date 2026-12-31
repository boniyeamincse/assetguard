# Assets

## In short

Assets is the list of everything the organisation must protect: servers, websites, applications and devices.

## Who uses it

| Person | What they do |
|---|---|
| Security Team | Reviews discovered assets, sets how critical they are |
| Project Owner | Follows the assets they own |
| Team leader and engineer | See the assets their team is responsible for |

## Example

A scan finds `10.0.0.5` with a web server on port 443. AssetGuard adds it as an asset. The Security Team marks it critical and gives it to the Payments team. The next scan updates the same asset instead of adding it again.

## Information it keeps

- **Asset:** name, type, owner, teams, how critical it is, first and last seen
- **Address:** IP addresses and hostnames, now and in the past
- **Service:** open ports and what runs on them

## Pages

| Page | Purpose |
|---|---|
| Asset list | `/assets/` |
| Asset detail | Risk score, vulnerabilities by severity, services, history |

## Rules

- [Asset risk](../product/rules.md#4-asset-risk): how the score is calculated
- An asset with history is retired, not deleted
- The same address never creates two assets

## Works with

- **[scans](scans.md):** adds and updates assets
- **[vulnerabilities](vulnerabilities.md):** each vulnerability belongs to one asset
- **[targets](targets.md):** a target contains assets

## Progress

The activity log records asset creation, edits and deletion by asset code. Asset lists, counts and risk scores use only records the viewer can access. Defects are fixed in step 1.8 in [phase 1](../development/plan/phase-1.md); addresses and services come in step 2.6 in [phase 2](../development/plan/phase-2.md). Tables: [database design](../architecture/database.md).
