# Roadmap

The [development plan](../development/plan/README.md) divides each phase into steps. Backend work comes first; the installer and container split follow as a separate infrastructure track, which must be finished before the first public release with scanning.

Each phase ends with a usable version. A phase starts only when the previous one meets its completion criteria.

## Phase 1: Secure foundation

A scanner multiplies the effect of any access-control gap, so these come first.

- Enforce the [permission matrix](../security/scanner-security.md#permissions) on every page and action
- Accept data changes only by POST with CSRF protection
- Write the append-only audit log
- Check the type and size of evidence uploads, and serve them only to permitted users
- Serve all interface assets locally
- Move to PostgreSQL for development and tests
- Add the team leader position to teams
- Make settings and SLA days work, and build the first overview
- Add the license check and third-party notices to CI

**Done when** automated tests cover every role against every action and the application works with internet access blocked.

### Infrastructure track

- Split the container into `proxy`, `web`, `scanner` and `db`
- Build the `assetguard` command and first sign-in guide

**Done when** the [release tests](../deployment/installation-and-operations.md#release-tests) pass.

## Phase 2: Targets, discovery and assets

- Targets with approval, exclusions, scan windows and speed limits
- Job queue, scan stages, progress, cancel and recovery
- Host, port, service, web, TLS and DNS discovery
- Automatic asset inventory with change history

**Done when** a `/24` test network is inventoried correctly, a second scan creates no duplicates, and the scope test suite shows no traffic outside the target.

## Phase 3: Vulnerability scanning

- Nuclei templates and AssetGuard's own checks
- Web crawling, passive web checks, and opt-in injection tests such as SQL injection and cross-site scripting
- Deduplication, severity, evidence, false positives and SLA dates
- Signed rule updates, online and offline

**Done when** detection and false-positive rates against the test lab are measured and published, and every reported vulnerability has evidence.

## Phase 4: Remediation management

- Plans, tasks and fix guidance; suggested grouping
- Team leaders, team board, My Work and review step
- Automatic retest and task closing
- Extension, risk acceptance and false-positive requests
- Reminders and escalation

**Done when** a team leader and two engineers can take a set of test vulnerabilities from discovery to verified fix inside AssetGuard, and a failed retest returns the work correctly.

## Phase 5: Continuous management

- Scheduled scans
- Reports, scan comparison, and OWASP and CWE views
- SLA and time-to-fix measures
- Prioritisation with KEV and EPSS
- Version-based CVE matching, labelled as potential until confirmed

**Done when** scheduled scans run unattended for two weeks in the test lab without lost or duplicate results, and report figures match the database.

## Phase 6: Advanced web and API scanning

- Login sessions with encrypted credentials
- Browser-based crawling of JavaScript applications
- API scanning from OpenAPI files
- Built-in callback server for vulnerabilities that give no direct response

**Done when** the logged-in areas of the test applications are crawled and tested without logging out or changing data unexpectedly.

## Test lab

The lab runs in containers on an isolated network and holds deliberately vulnerable open-source applications, clean applications for measuring false positives, and small services written for scope tests. Tests never scan public systems.
