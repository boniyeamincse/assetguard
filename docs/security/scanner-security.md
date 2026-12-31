# Scanner Security

Status: planned. For the current application, see the [security notes](README.md).

A vulnerability scanner can harm systems if misused, and its database lists an organisation's weaknesses. These controls are requirements, not options.

## Permission to scan

- Only scan systems the organisation owns or has written permission to test.
- A Security Team member adds a target and states why scanning is permitted. A Super Admin approves it. A Super Admin's own target needs their recorded confirmation that scanning is permitted.
- Approval is checked when a scan is queued and again when it starts. Revoking it cancels running scans.
- Changing a target's address, adding subdomains, or allowing injection tests requires new approval.

## Permissions

| Action | Super Admin | Security | Team leader | Engineer | Owner | Management |
|---|---|---|---|---|---|---|
| Add a target | Yes | Yes | No | No | No | No |
| Approve or revoke a target | Yes | No | No | No | No | No |
| Start or cancel a scan | Yes | Yes | No | No | No | No |
| View assets | All | All | Team's | Team's | Own | All |
| Edit assets | All | All | No | No | No | No |
| Retire assets | Yes | No | No | No | No | No |
| View vulnerabilities | All | All | Team's | Assigned | On own assets | All |
| View request and response evidence | All | All | Team's | Assigned | On own assets | No |
| Change severity | Yes | Yes | No | No | No | No |
| Create plans; give tasks to a team | Yes | Yes | No | No | No | No |
| Assign tasks to members; set earlier dates | Yes | Yes | Team's | No | No | No |
| Work on and submit tasks | No | No | Assigned | Assigned | No | No |
| Review fixes | Yes | Yes | Team's | No | No | No |
| Request a retest outside a task | Yes | Yes | No | No | No | No |
| Request an extension | Yes | Yes | Team's | Assigned | No | No |
| Decide extensions and false positives | Yes | Yes | No | No | No | No |
| Report a false positive | Yes | Yes | Team's | Assigned | No | No |
| Request risk acceptance | Yes | Yes | Team's | No | No | No |
| Decide risk acceptance | Yes | No | No | No | No | No |
| View plans and progress | All | All | Team's | Team's | On own assets | All |
| Comment | All | All | Team's | Assigned | On own assets | No |
| Create reports | All | All | Team's | Assigned | On own assets | All, without evidence |
| Manage users, settings and rules; view the audit log | Yes | No | No | No | No | No |

"Engineer" is a user with the Software Team role. "Team leader" is an engineer who leads a team, and the column applies only to that team. Nobody decides their own remediation request or reviews their own fix, whatever their role; an installation therefore needs at least two Super Admins to accept a risk requested by one of them.

"Assigned" means part of a task assigned to the user. "Team's" means part of a task given to the team, or an asset the team is responsible for. Every view and download enforces this on the server; hiding a button is not enough. A record the user may not see returns 404.

## Staying in scope

1. The scope module makes the decision, using the target, its exclusions and a fixed deny list.
2. The deny list always covers loopback, link-local (including cloud metadata addresses), multicast, and AssetGuard's own networks and services.
3. Private addresses are allowed only when an approved target includes them.
4. A domain is resolved first. Its addresses are contacted only if the target allows resolved addresses or another approved target includes them.
5. Redirects and discovered links are checked again before use.
6. Deny lists are also passed to each tool that supports them.

**Remaining risk:** a tool may resolve a name again and get a different address than the one checked. Where a tool allows it, AssetGuard passes the checked address. Scope tests cover each tool, and administrators should also restrict the scanner's outbound traffic with a firewall.

## Avoiding harm

- Speed limits apply to each host and to the whole installation.
- Denial-of-service, password-guessing and destructive checks are excluded.
- Injection tests need approval for each target.
- A host that keeps failing or slowing down is skipped, and the scan is marked partial.
- One "stop all scans" button is available to Super Admins.

## Isolating the scanner

- The scanner runs as a normal user without extra Linux capabilities, with a read-only file system and a small temporary area. It has no access to the Docker socket.
- Tools run as a different user from the worker, with an empty environment, so they cannot read database credentials.
- CPU, memory, process, output and time limits apply to each tool.
- The scanner's database account cannot change users, permissions or settings, and cannot edit or delete audit entries.

## Handling results

- Everything received from a target is untrusted. It is size-limited, stored as text and escaped on every page and in every report.
- CSV cells that start with a formula character are neutralised. Today's CSV export does not do this; phase 1 fixes it.
- Cookies, authorisation headers and known secret formats are removed from evidence before saving.
- Evidence uploads are limited by type and size, stored outside the web root, and downloaded only after a permission check.

## Protecting secrets

- Login details for web scans are encrypted, with the key stored separately from the database. They can be replaced but never displayed.
- Backups contain sensitive data and must be encrypted. The encryption key is backed up separately.
- HTTPS and secure cookies are required outside local testing.

## Audit log

Recorded: sign-ins and failures, user and role changes, target approvals, scan start and cancel, severity changes, task assignment and review, decisions on requests, evidence views, exports, setting changes and rule updates. Each entry has the user, time, address, action, record, and old and new values without secrets. Entries cannot be edited or deleted in the application.

## Required tests

- Every role against every action
- Separation of duties: nobody can approve their own request or fix
- Scope: redirects, changing DNS answers, IPv6 forms, exclusions, and overlapping targets
- Hostile target content: very large responses, invalid data, scripts in page titles and banners
- Argument injection through target names
- Rule packs that are unsigned, altered, or contain unsafe file paths
