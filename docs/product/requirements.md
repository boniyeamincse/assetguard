# Product Requirements

Status: approved direction, not yet implemented.

## Purpose

AssetGuard is an open-source, self-hosted security platform. An organisation enters an IP address, IP range or domain. AssetGuard finds what is there, keeps it as an asset inventory, scans it for vulnerabilities, and helps teams plan, assign and complete the fixes until a rescan confirms them.

Everything runs inside the installation. No external scanner, project-management tool, account or cloud service is needed.

## What makes it different

Many scanners stop at a list of problems, and the work moves to another tool. AssetGuard covers the full cycle in one place:

```
Discover -> Inventory -> Scan -> Prioritise -> Plan -> Assign -> Fix -> Verify -> Report
```

The aim is to be the better choice for getting vulnerabilities **fixed**. Detection depth will grow with each release and is measured openly in the test lab; it should not be advertised as better than another product without published results.

## Users

One installation serves one organisation, using the five existing roles.

| Role | Main need |
|---|---|
| Super Admin | Approve targets and accepted risks, manage users, scan limits and updates |
| Security Team | Add targets, run scans, review and assign vulnerabilities |
| Software Team (engineer) | See assigned tasks, follow fix steps, submit the fix for verification |
| Team leader (a position within a team) | Assign work to members, balance workload, review fixes, meet deadlines |
| Project Owner | See the risk of the assets they own |
| Management Viewer | See overall risk, trends and reports |

## Terms

| Term | Meaning |
|---|---|
| Target | What a user enters and is permitted to scan: an IP, a CIDR range or a domain |
| Asset | A host or application found inside a target, or added by hand |
| Service | A network port on an asset and what listens there |
| Scan | One run of a scan profile against one target or asset |
| Finding | One observation of a problem during one scan |
| Vulnerability | The lasting record of a problem on an asset, across all scans |
| Task | One piece of remediation work that fixes one or more vulnerabilities |
| Plan | A remediation goal with a deadline, made of tasks |

Example: target `10.0.0.0/24` contains asset `10.0.0.5`, which has service `443/tcp`, which has the vulnerability "TLS certificate expired" (Medium), seen in three scans.

## Functional requirements

Phase numbers refer to the [roadmap](roadmap.md).

### Targets
| ID | Requirement | Phase |
|---|---|---|
| T-1 | Add an IPv4 or IPv6 address, CIDR range or domain; import many from CSV | 2 |
| T-2 | A target cannot be scanned until a Super Admin approves it. Widening its scope requires new approval | 2 |
| T-3 | Each target has exclusions, an allowed scan window and a speed limit | 2 |
| T-4 | A domain target states whether its subdomains and resolved addresses are in scope | 2 |
| T-5 | Store encrypted login details for authenticated web scans | 6 |

### Discovery and assets
| ID | Requirement | Phase |
|---|---|---|
| D-1 | Find live hosts, open TCP ports, services, web servers, technologies and TLS certificates | 2 |
| D-2 | Find subdomains using DNS and certificates, without sending the domain to third parties | 2 |
| D-3 | Create or update assets automatically, without creating duplicates on later scans | 2 |
| D-4 | Show new, changed and disappeared assets and services since the previous scan | 2 |
| A-1 | Each asset has an owner, teams, criticality, services, vulnerabilities by severity, and a risk score | 2 |
| A-2 | Assets can still be added by hand, and duplicates merged | 2 |

### Scans
| ID | Requirement | Phase |
|---|---|---|
| S-1 | Start, watch and cancel a scan; show the current stage and progress | 2 |
| S-2 | Provide the Discovery, Quick, Full and Web profiles | 2-3 |
| S-3 | A failed stage is reported. An incomplete scan is never shown as complete or clean | 2 |
| S-4 | Schedule scans once, daily, weekly or monthly | 5 |
| S-5 | Scan web applications that need a login or rely on JavaScript, and APIs from an OpenAPI file | 6 |

### Vulnerabilities
| ID | Requirement | Phase |
|---|---|---|
| V-1 | Record severity, CVSS, CWE, CVE, location, evidence and recommended fix | 3 |
| V-2 | A problem seen again updates the same vulnerability instead of creating another | 3 |
| V-3 | A closed problem that returns is reopened, with history | 3 |
| V-4 | A user can change the severity or mark a false positive, with a reason; later scans respect it | 3 |
| V-5 | Set the due date from severity using configurable SLA days | 3 |
| V-6 | Marking a vulnerability as fixed starts a retest, which verifies or reopens it | 4 |
| V-7 | Prioritise using known exploitation (CISA KEV) and exploit probability (EPSS) | 5 |

### Remediation

Details are in [remediation management](../modules/remediation.md).

| ID | Requirement | Phase |
|---|---|---|
| M-1 | Create a task that fixes one or many vulnerabilities, and group tasks into a plan with a goal and deadline | 4 |
| M-2 | A team leader assigns tasks to members and sees workload, blocked and overdue work | 4 |
| M-3 | An engineer sees their tasks, fix steps and evidence, and submits the fix with a note | 4 |
| M-4 | The leader reviews, then AssetGuard retests. A task closes only when every linked vulnerability is verified | 4 |
| M-5 | Request and decide extensions, risk acceptance and false positives, with separation of duties | 4 |
| M-6 | Remind and escalate by due date | 4 |
| M-7 | Suggest grouping vulnerabilities that share the same fix | 4 |
| M-8 | Report SLA performance, time to fix and reopened fixes | 5 |

### Reports, settings and audit
| ID | Requirement | Phase |
|---|---|---|
| R-1 | Executive, technical and per-asset reports in PDF; vulnerability lists in CSV | 5 |
| R-2 | Compare two scans: new, fixed and remaining | 5 |
| R-3 | Group vulnerabilities by OWASP Top 10 and CWE | 5 |
| C-1 | Update detection rules online or from a file, for networks without internet access | 3 |
| C-2 | Record sign-ins, approvals, scans, exports and changes in an append-only audit log | 1 |

## Quality requirements

| Area | Requirement |
|---|---|
| Installation | One command installs everything, including HTTPS and secrets, with Docker as the only requirement |
| Operation | Backups, migrations, restarts and clean-up run automatically; a failed update rolls back |
| Offline use | All pages and scans work without internet access. Only online rule updates need it |
| Privacy | No telemetry. Target data never leaves the installation |
| Safety | Scans stay in the approved scope and within speed limits, and do not run destructive checks |
| Reliability | A restart of any service does not lose scans or duplicate results |
| Responsiveness | Pages stay usable while scans run. Limits are measured and published in phase 2 |
| Accessibility | WCAG 2.2 level AA; severity is never shown by colour alone |
| Languages | English first; all text is translatable, with Bangla planned |

## Standards

| Standard | Use |
|---|---|
| CVE, CWE | Identify vulnerabilities and weakness types |
| CVSS v3.1 and v4.0 | Score severity; the version is always stored with the score |
| OWASP Top 10, OWASP WSTG | Measure and report web test coverage |
| OWASP ASVS | Security requirements for AssetGuard itself |
| CycloneDX | Software bill of materials for each release |

Following these standards is not a certification. AssetGuard must not claim that a scan proves compliance with any standard.

## Out of scope

- Exploiting vulnerabilities beyond the minimum needed to confirm them
- Denial-of-service and password-guessing tests
- Integration with Jira or other project tools; remediation is managed here
- General project management such as sprints and time tracking
- Agents installed on hosts or inside applications
- Several organisations in one installation
- Matching the depth of long-established commercial web scanners in the first releases

## Success measures

- A team can take a vulnerability from discovery to verified fix without leaving AssetGuard.
- Known vulnerabilities in the project's test lab are found, and the detection and false-positive rates are published for each release.
- Scanning an unchanged target twice creates no new assets or vulnerabilities.
- No request is sent outside the approved scope in the scope test suite.
