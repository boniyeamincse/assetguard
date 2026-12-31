# Installation and Operations Design

Status: planned. To install the current version, see [deployment and troubleshooting](deployment_and_troubleshooting.md).

## Goal

Someone who can use a terminal, but does not know Django, PostgreSQL or the scanning tools, can install AssetGuard, keep it running and update it. Docker is the only requirement.

## Installation

```bash
# Download and unpack a release, then:
./assetguard install
```

The command does everything else:

1. **Check** Docker, Compose, processor type, memory, free disk space and ports. If something is wrong, say what and how to fix it, and change nothing.
2. **Create secrets**: database passwords, application key and encryption key, readable only by the installing user.
3. **Load the images** for this release, fixed by digest.
4. **Start** the services in order and apply database migrations.
5. **Wait** until every service is healthy.
6. **Show** the address and a one-time setup link.

Running it again is safe: it continues or repairs an installation and never replaces existing secrets or data.

Releases include checksums and a signature. The instructions verify them before running anything, and do not pipe a download straight into a shell.

### First sign-in

The setup link opens a short guide: create the first Super Admin, set the organisation and time zone, choose HTTPS, and add a first target. The link works once and expires, so a stranger who finds the address first cannot take over the installation.

### Without internet access

An offline release holds the images and rule pack as files. The same command installs from them.

### Platforms

| Platform | Support |
|---|---|
| Linux, x86-64 and ARM64 | Full |
| Windows and macOS with Docker Desktop | Evaluation only; its network layer can affect discovery results |

## Services

| Service | Job |
|---|---|
| `proxy` | Caddy (Apache-2.0): HTTPS and the only published ports |
| `web` | Django application |
| `scanner` | Scan worker and scheduled jobs |
| `db` | PostgreSQL, not reachable from outside |
| `init` | Runs once at start: checks settings and applies migrations, then exits |

### HTTPS choices

| Choice | When |
|---|---|
| Local certificate (default) | Internal networks. Browsers warn until the organisation trusts the certificate authority |
| Own certificate | The organisation issues certificates |
| Let's Encrypt | A public domain; contacts an outside service, so it must be chosen |
| Existing proxy | HTTPS is already provided elsewhere |

## What runs automatically

| Task | Behaviour |
|---|---|
| Start after a reboot | All services return and interrupted scans resume |
| Database migrations | Applied once at start, under a lock |
| Backup | Daily, with 7 daily and 4 weekly copies kept |
| Scheduled scans, retests, reminders, escalation | Run by the scanner service |
| Data retention and log rotation | Old data and logs are removed as configured |
| Health checks | Every service; problems appear on the System Health page and are sent to Super Admins |

Some steps stay manual on purpose: approving a target, confirming priorities, accepting a risk and reviewing a fix. These need a responsible person.

## When something goes wrong

| Problem | Response |
|---|---|
| A service stops | Docker restarts it |
| A scanning tool hangs or uses too much memory | Only that tool is stopped; the stage is retried, then marked failed |
| The scanner stops during a scan | The unfinished stage runs again without duplicate results |
| The database is unavailable | `web` shows a clear message; jobs wait and continue |
| Disk space is low | Warn at 80%. At 90%, stop new scans but keep the website available |
| A migration fails | The new version does not start; the message gives the restore command |
| A rule update is invalid | It is rejected and the current rules stay active |
| Backups stop working | A warning is shown until one succeeds |

## Commands

| Command | Purpose |
|---|---|
| `./assetguard status` | Service health, version, last backup |
| `./assetguard doctor` | Find common problems and suggest fixes |
| `./assetguard update` | Update safely |
| `./assetguard backup`, `restore <file>` | Save or restore data |
| `./assetguard reset-admin` | Create a new one-time sign-in link |
| `./assetguard logs` | Show logs |
| `./assetguard support-bundle` | Collect diagnostic details without passwords, targets or vulnerabilities |
| `./assetguard uninstall` | Remove the services and keep data; deleting data needs a separate, typed confirmation |

The script is a thin layer over Docker Compose, so administrators can use Compose directly.

## Updates

1. Check that the new version can be reached from the current one, and that there is enough disk space.
2. Verify the release signature.
3. Wait for running scans to finish their stage.
4. Make a backup and check that it can be read.
5. Start the new version, apply migrations and check health.
6. If this fails, return to the previous images and restore the backup.

Automatic updates are optional and off by default. They run from a timer on the host. The application never gets access to the Docker socket, because that would give a compromised website control of the whole server.

## Backups

A backup holds the database, uploads, settings and rule pack version. It is encrypted. The encryption key is shown once during setup and must be stored elsewhere: **without it, a backup cannot be restored on a new server.**

Backups on the same disk do not protect against losing that disk. AssetGuard warns until a second location is configured, such as a mounted network folder.

## Container rules

- Fixed versions and digests; never `latest`
- Normal users, read-only file systems, no added Linux capabilities, and no privileged containers
- CPU, memory and process limits, so a scan cannot starve the website
- Separate networks: only `proxy` is published, and `db` has no route out
- Vulnerability scan and software bill of materials for every image; signed releases

## Kubernetes and high availability

Not planned for the first releases. One server with Docker Compose is far easier to install and support, and fits one organisation. More `scanner` containers can be added when measurements show the need.

## Release tests

A release is published only when these pass on clean virtual machines for each fully supported platform:

- Install with and without internet access
- Install again over an existing installation
- Reboot, and stop each service during a scan
- Fill the disk to the warning and stop limits
- Update from the previous version, including a deliberately failed update that must roll back
- Restore a backup on a new server
- A person who has not used AssetGuard installs it using only the guide

No software can promise to have no problems. The aim is that failures are contained, visible and recoverable.
