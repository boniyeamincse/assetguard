# Phase 2: Targets and Discovery

Design: [scanner engine](../../architecture/scanner-engine.md), [platform](../../architecture/platform.md), [database](../../architecture/database.md), [scanner security](../../security/scanner-security.md).

**Never scan a public or company system while developing.** Use only containers started by the tests.

## 2.1 Targets and approval

**Build:** `apps/targets` with target and exclusion models, normalisation (IPv4, IPv6, CIDR, IDNA), add, CSV import, approve, reject and revoke services, and pages. Reject ranges larger than a `/16` for IPv4 or `/112` for IPv6. Changing scope returns the target to `pending`.

**Tests:** equal values in different forms are one target; a Super Admin's own target needs the written confirmation (ACC-5a); a Security user cannot approve; import reports errors by line and saves nothing if any line is wrong.

## 2.2 Scope module

**Build:** `scanner/scope/` with one function, `check(address_or_url, scope_snapshot) -> Decision(allowed, reason)`. No network or database access except a resolver passed in. Fixed deny list from the security document.

**Tests (write first):** every rule under "Staying in scope"; IPv4 inside IPv6, decimal and octal forms, trailing dots, redirects, changing DNS answers, overlapping targets, exclusions.

## 2.3 Job queue

**Build:** Procrastinate with its Django integration. `core/jobs.py` is the only place that starts jobs. Queues `scans` and `maintenance`. Command: `make worker`. Move auto-close, reminders and daily snapshot to periodic jobs.

**Tests:** a rolled-back transaction queues nothing; a job running twice has one effect; a periodic job runs once with two workers.

## 2.4 Scan records and states

**Build:** Give each job queue its own worker, so that a long scan does not hold up maintenance. `apps/scans` with profile, scan, stage and finding models, and the `request_scan` and `request_cancel` services. Store scope (`apps.targets.selectors.scope_snapshot`) and settings snapshots. When the worker starts a scan, it adds its own networks to `own` (in a container; elsewhere only its own addresses). Allow only the state changes in the platform document.

**Tests:** SCN-1, SCN-3 and SCN-4; editing a target does not change a queued scan; revoking approval cancels its scans.

## 2.5 Tool runner

**Build:** `scanner/tools/runner.py`: argument list without a shell, empty environment, private temporary folder, time and output limits, line-by-line reading, stopping the whole process group. The `ToolAdapter` protocol, and a fake tool for tests. Pinned tool versions and checksums in `scanner/tools/versions.toml`, with `make tools` to download them.

**Tests with the fake tool:** hang, crash, endless output, invalid JSON, child processes, a target name starting with `-`, and no secret visible in the environment.

## 2.6 Asset addresses and services

**Build:** `Address` and `Service` models, `identifies` on the address, `origin`, first and last seen. `record_observation()` uses insert-or-update. Merge and retire services. Copy `server_ip` and `domain` into addresses. Vulnerabilities protect their asset from deletion.

**Tests:** the same observation twice; 10 parallel observations; merge keeps all vulnerabilities and history; migration of current assets.

## 2.7 Host and port discovery

**Build:** First the tools in the Docker image, started as a different user that cannot read `/proc` entries, files or settings of the worker and the website. Check whether the Naabu build needs `libpcap`. Naabu adapter in connect mode, without `-sV`. The scope, resolve, ports and save stages, added to `STAGES` in `scanner/orchestrator/run.py`. After resolving a domain, wait if a running scan covers one of its addresses (SCN-3); `may_share_a_host()` cannot see this. Discovery profile.

**Tests:** parser against recorded output of the pinned version; integration test on an isolated container network: correct hosts and ports, and no traffic to an excluded host.

## 2.8 Web, TLS and DNS discovery

**Build:** httpx, tlsx and dnsx adapters with update checks and uploads off. Subdomains from a permissively licensed wordlist and certificate names. Record product, version, technologies and certificate details.

**Tests:** recorded output; redirect to an excluded host is not followed; wildcard DNS does not create thousands of assets; hostile page titles are escaped.

## 2.9 Cancel and recovery

**Build:** heartbeat, cancel checks inside a stage, a stop at the end of the scan times, retry of an unfinished stage, and a periodic job that finds stopped scans.

**Tests:** stop the worker during each stage and restart it: no lost or duplicate assets; cancel ends the tool process within 10 seconds.

## 2.10 Discovery, target and scan pages

**Build:** the target, scan, new scan and discovery pages in the [interface document](../../product/ui.md); progress through htmx, which stops when the scan ends; a page to merge two assets (`merge_assets()` exists); OV-10, OV-11, OV-12 and SC-1.

**Tests:** permissions; every scan state, including partial with its reason; empty lists.

**Phase done when** the roadmap's phase 2 criteria are met. Record measured scan times and memory use here.
