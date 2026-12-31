# Scanner Security

Status: planned. For the current application, see the [security notes](README.md).

A vulnerability scanner can harm systems if misused, and its database lists an organisation's weaknesses. These controls are requirements, not options.

## Permission to scan

- Only scan systems the organisation owns or has written permission to test.
- A Security Team member adds a target and states why scanning is permitted. A Super Admin approves it. A Super Admin's own target needs their recorded confirmation that scanning is permitted.
- Approval is checked when a scan is queued and again when it starts. When it ends early, because it is withdrawn or needs renewing after a change, waiting scans are cancelled and running ones are told to stop.
- A scan keeps the scope and settings it was queued with. At its start they can only become narrower: new exclusions, a lower speed and withdrawn approvals of other targets count at once.
- Changing a target's address, reason or what it includes, allowing injection tests, or removing an exclusion requires new approval. Adding an exclusion does not.
- An approval counts only for the target as the approver saw it. If it changed in the meantime, they must read it again.

## Permissions

This table shows the roles as installed. Except for Super Admin, administrators can change them and add their own; see [accounts](../modules/accounts.md#how-access-is-decided).

Only Super Admins can view the audit log. This permission cannot be assigned to another role.

**Working today**

| Action | Super Admin | Security | Team leader | Engineer | Owner | Management |
|---|---|---|---|---|---|---|
| View assets | All | All | Team's | Team's, and with work assigned | Own | All |
| Add assets | Yes | Yes | No | No | No | No |
| Edit assets | All | All | No | No | No | No |
| Retire, merge and delete assets | Yes | No | No | No | No | No |
| View, add and change scan targets | Yes | Yes | No | No | No | No |
| Approve, reject or withdraw a scan target | Yes | No | No | No | No | No |
| View, start and cancel scans | Yes | Yes | No | No | No | No |
| View vulnerabilities | All | All | Team's | Assigned | On own assets | All |
| View evidence | All | All | Team's | Assigned | On own assets | No |
| Upload evidence, delete own uploads | All | All | Team's | Assigned | No | No |
| Report by hand, edit, triage, reject, close | All | All | No | No | No | No |
| Change severity | All | All | No | No | No | No |
| Assign | All | All | Team's, to its members | No | No | No |
| Start and resolve work | All | All | Assigned | Assigned | No | No |
| Record a retest | All | All | No | No | No | No |
| Reopen | All | All | No | No | On own assets | No |
| Accept a risk | Yes | No | No | No | No | No |
| Comment | All | All | Team's | Assigned | On own assets | No |
| Create reports | All | All | Team's | Assigned | On own assets | All, without evidence |
| View teams | All | All | Own teams | Own teams | Own teams | All |
| Create a team, and lead it | Yes | Yes | Yes | Yes | Yes | No |
| Edit a team, manage its members | All | No | Team's | No | No | No |
| Delete teams | Yes | No | No | No | No | No |
| Manage users, roles and settings; view the audit log | Yes | No | No | No | No | No |

**Planned, with the module that needs it**

| Action | Super Admin | Security | Team leader | Engineer | Owner | Management |
|---|---|---|---|---|---|---|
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

"Engineer" is a user with the Software Team role. "Team leader" is someone with the Team Leader role in a team, shown here together with the Software Team role; the column applies only to that team. Nobody decides their own remediation request or reviews their own fix, whatever their role; an installation therefore needs at least two Super Admins to accept a risk requested by one of them.

"Assigned" means assigned to the user, or part of a task assigned to them. A vulnerability the user reported counts too, except for working on it. "Team's" means assigned to the team, or on an asset the team is responsible for. Every view and download enforces this on the server; hiding a button is not enough. A record the user may not see returns 404.

## Staying in scope

1. The scope module makes the decision, using the target, its exclusions and a fixed deny list.
2. The deny list always covers loopback, link-local (including cloud metadata addresses), multicast, and AssetGuard's own networks and services. The administrator lists the last in `OWN_NETWORKS`. The scanner adds the address of the database and its own: in a container the whole container network, on an ordinary machine only its own addresses, because the network around it is the one people want to scan.
3. Private addresses are allowed only when an approved target includes them.
4. A domain is resolved first. If any of its addresses may not be contacted, the domain is refused, because a tool may use any of them. Its addresses are contacted only if the target allows resolved addresses or another approved target includes them.
5. Redirects and discovered links are checked again before use.
6. An exclusion counts for every scan, also when it belongs to another target or one that is not approved.
7. Addresses in unusual forms, such as `127.1` or `0x7f000001`, are refused, because programs read them in different ways.
8. Deny lists are also passed to each tool that supports them.

**Remaining risk:** a tool may resolve a name again and get a different address than the one checked. Where a tool allows it, AssetGuard passes the checked address. Scope tests cover each tool, and administrators should also restrict the scanner's outbound traffic with a firewall.

## Avoiding harm

- Speed limits apply to each host and to the whole installation.
- Denial-of-service, password-guessing and destructive checks are excluded.
- Injection tests need approval for each target.
- A host that keeps failing or slowing down is skipped, and the scan is marked partial.
- One "stop all scans" button is available to Super Admins.

## Isolating the scanner

- The scanner runs as a normal user, whose only extra rights are the three described below, with a read-only file system and a small temporary area. It has no access to the Docker socket.
- Tools run as a different user from the worker, with an empty environment, so they cannot read database credentials, uploads or the settings of other processes. The Docker image does this (`SCANNER_TOOLS_USER`). For it, the scan worker has the rights to change user and to stop programs of other users, but becoming root gives it no further rights.
- An installation without Docker runs tools as the worker's own user unless `SCANNER_TOOLS_USER` is set, and the worker needs those rights for it. There, a tool that a hostile host has taken over could read the worker's settings.
- Inside the image, the database accepts only a password that is generated at the first start and readable by root.
- Time, memory, output and file size limits apply to each tool (`backend/scanner/tools/runner.py`). Its children are stopped with it. The number of processes and the processor share are limited by the container.
- Tools are downloaded only in the pinned version and only with the expected SHA-256.
- The scanner's database account cannot change users, permissions or settings, and cannot edit or delete audit entries.

## Handling results

- Everything received from a target is untrusted. It is size-limited, stored as text and escaped on every page and in every report.
- CSV cells that start with a formula character are neutralised.
- Cookies, authorisation headers and known secret formats are removed from evidence before saving.
- Evidence uploads are limited by type and size, stored outside the web root, and downloaded only after a permission check.

## Protecting secrets

- Login details for web scans are encrypted, with the key stored separately from the database. They can be replaced but never displayed.
- Backups contain sensitive data and must be encrypted. The encryption key is backed up separately.
- HTTPS and secure cookies are required outside local testing.

## Audit log

Recorded: sign-ins and failures, user and role changes, asset changes, vulnerability status changes and assignments, retests, target approvals, scan start and cancel, severity changes, task assignment and review, decisions on requests, evidence views, exports, setting changes and rule updates. Each entry has the user, time, address, action, record, and old and new values without secrets. Entries cannot be edited or deleted in the application.

## Required tests

- Every role against every action
- Separation of duties: nobody can approve their own request or fix
- Scope: redirects, changing DNS answers, IPv6 forms, exclusions, and overlapping targets
- Hostile target content: very large responses, invalid data, scripts in page titles and banners
- Argument injection through target names
- Rule packs that are unsigned, altered, or contain unsafe file paths
