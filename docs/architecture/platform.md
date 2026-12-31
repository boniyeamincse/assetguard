# Platform Architecture

Status: planned. For the code as it is today, see the [overview](current-system.md).

## Services

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| P[proxy: Caddy]
    P --> W[web: Django]
    W --> D[(db: PostgreSQL<br/>data and job queue)]
    S[scanner: Python worker] --> D
    S -->|runs| T[Bundled tools and own checks]
    T -->|approved scope only| N[Targets]
```

| Service | Job | Network |
|---|---|---|
| `proxy` | HTTPS; the only published service | Browser and `web` |
| `web` | Pages, permissions, starting scans, reports | `proxy` and `db` |
| `scanner` | Runs queued jobs and schedules, saves results | `db` and targets |
| `db` | PostgreSQL: application data and job queue | Internal only |

One command [installs and starts](../deployment/installation-and-operations.md) everything. `web` and `scanner` are built from the same `backend/` code, but only the `scanner` image contains the scanning tools. A heavy or crashing scan therefore cannot take the website down.

An organisation that already has a reverse proxy can use it instead of the bundled one.

## Languages

Python remains the main language: web application, scan orchestration, own checks and result processing. The bundled discovery and scanning tools are Go programs run as separate processes. Another language may be added where it has a clear benefit, behind the same tool interface.

## Code layout

New parts are marked `+`.

```
backend/
├── apps/
│   ├── accounts/  audit/  dashboard/  notifications/
│   ├── reports/   settings/  teams/
│   ├── assets/             services on an asset, risk score
│   ├── vulnerabilities/    lasting vulnerability records and workflow
│   ├── targets/          + scope, approval, exclusions
│   ├── scans/            + profiles, scans, stages, findings, schedules
│   └── remediation/      + plans, tasks, reviews, requests, escalation
├── scanner/              + engine; no web pages
│   ├── orchestrator/       runs the stages of a scan
│   ├── scope/              decides whether an address may be contacted
│   ├── tools/              one adapter for each bundled tool
│   ├── checks/             AssetGuard's own checks
│   ├── normalize/          converts tool output to one common format
│   └── ingest/             saves assets, services and vulnerabilities
└── core/
infra/docker/
├── web/  scanner/  proxy/  + one folder each
└── docker-compose.yml
assetguard                + install, update, backup and other commands
rules/                    + AssetGuard's own rule files and their tests
```

Discovery is a page over `assets` and `scans` data, so it needs no app of its own.

**Dependency rule:** `scanner` may use the services of `apps`. `apps` never import `scanner`; they only add jobs to the queue. This lets the website run without any scanning tool installed.

## How a scan runs

1. A user starts a scan. `web` checks permission, target approval and the scan window.
2. In one database transaction, `web` saves the scan with a copy of its scope and settings, and queues the job.
3. `scanner` takes the job and checks approval again.
4. Each stage runs, saves its results and updates progress.
5. The page reads progress every few seconds through htmx.

### Scan states

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    queued --> cancelled
    running --> queued: must wait, or its scanner stopped
    running --> completed
    running --> partial: a stage failed
    running --> failed: no usable result
    running --> cancelled
```

- **Cancel:** every 3 seconds, also while a tool runs, the scanner looks for a cancel request. It then stops the tool with all its child processes.
- **Scan times:** when the scan times of the target end, the scan goes back to the queue and continues when they begin again.
- **Crash recovery:** with the same check the scanner updates a heartbeat. Every minute a maintenance job looks for running scans without one for 2 minutes and queues them again. Finished stages are kept, and the unfinished stage continues from its last saved part, about a minute of work. Saving the same result twice has no effect. After 3 such recoveries the scan ends, so that it cannot stop the scanner for ever.
- **Limits:** each stage has a time limit, and only one scan at a time runs against a host.

## Job queue

[Procrastinate](https://procrastinate.readthedocs.io/) stores jobs in PostgreSQL, so no Redis is needed. It provides locks, retries and periodic jobs.

| Queue | Jobs |
|---|---|
| `scans` | Scan stages and retests |
| `maintenance` | Schedules, reminders, escalation, auto-close, retention and rule updates |

This is why development and tests use PostgreSQL and `psycopg` 3.

Built in step 2.3: `core/jobs.py` is the only file that uses the library. A module lists its jobs in `tasks.py`, and each job calls a service that is safe to run twice. Each queue has its own worker, so a long scan does not hold up `maintenance`. Until the containers are separated, both run in the single container. The apps queue a scan by name (`scanner.run_scan`); only workers import `scanner/tasks.py`.

## Migration from the single container

The current image keeps PostgreSQL 15 data in one volume and uploads in another. The upgrade guide written in the infrastructure track must cover backup, moving both volumes to the new Compose file, checking the result, and going back. The Compose file must keep the same PostgreSQL major version unless the guide includes a tested database upgrade.

## Capacity

Hardware requirements and concurrency limits are not known yet. They will be measured in the phase 2 test lab and published; until then no figures should be promised.
