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
| Merge asset | Join two records of one machine or website, opened from the asset page |

## Rules

- [Asset risk](../product/rules.md#4-asset-risk): how the score is calculated
- An asset that has vulnerabilities cannot be deleted, only retired
- A retired asset stays retired when a scan sees it again
- A website and the IP address it runs on are separate assets, because many sites can share one address
- Merging moves addresses, services and vulnerabilities to one asset; the other is retired and names it
- Scans that find the same address update one asset

## Works with

- **[scans](scans.md):** adds and updates assets
- **[vulnerabilities](vulnerabilities.md):** each vulnerability belongs to one asset
- **[targets](targets.md):** a target contains assets

## Progress

The activity log records asset creation, edits and deletion by asset code. Asset lists, counts and risk scores use only records the viewer can access. Parallel asset creation uses a locked yearly counter. Addresses, services, retiring and merging are built. Scans fill them, with the software, page title and certificate of each service. The Merge button is on the asset page. Tables: [database design](../architecture/database.md).
