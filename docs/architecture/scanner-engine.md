# Scanner Engine

Status: partly built. Discovery works: machines, ports, subdomains, websites and certificates (steps 2.7 and 2.8).

## Approach

AssetGuard's Python engine controls every scan and uses two sources of detection:

1. **Bundled open-source tools** for work that is already done well
2. **AssetGuard's own checks**, written by the project

Users never install or configure the tools separately. All code follows the [licensing policy](../legal/licensing-policy.md).

## Capabilities

This compares the general, publicly known capabilities of commercial web scanners with AssetGuard's own plan. It is not based on the code or rules of any product.

| Capability | AssetGuard | Phase |
|---|---|---|
| Host and port discovery | Naabu, dnsx | 2 |
| Web server and technology detection | httpx, tlsx | 2 |
| Crawling | Katana | 3 |
| Known vulnerabilities and misconfigurations | Nuclei with community templates | 3 |
| Injection tests | Nuclei fuzzing templates and own checks | 3 |
| JavaScript applications | Katana with bundled Chromium | 6 |
| Callback-based detection | Self-hosted Interactsh server | 6 |
| Sensors inside the application | Not planned | - |

## Bundled tools

Licenses were read from each project's repository on 31 December 2026, and for the pinned versions of Naabu, httpx, tlsx and dnsx on 1 January 2027. Their notices, and those of the Go libraries inside them, must be added when an image contains them.

| Tool | License | Use |
|---|---|---|
| Naabu | MIT | Host and port discovery |
| dnsx | MIT | DNS lookups, subdomain wordlists |
| httpx | MIT | Web servers, titles, technologies |
| tlsx | MIT | Certificates and TLS settings |
| Katana | MIT | Crawling |
| Nuclei and nuclei-templates | MIT | Template-based detection |
| Interactsh server | MIT | Callback server inside the installation (phase 6) |

Not used:

| Tool | Reason |
|---|---|
| Nmap, and its `nmap-service-probes` data | Its own license restricts use inside other products. Naabu's `-sV` option uses this data, so it stays off |
| subfinder | Sends the target domain to third-party services |
| ZAP | Good license (Apache-2.0), but needs Java and overlaps with the tools above. Reconsider in phase 6 |

## Stages

| # | Stage | Input | Output |
|---|---|---|---|
| 1 | Scope | Target | Allowed addresses and names |
| 2 | Resolve | Domains | Addresses, subdomains |
| 3 | Hosts and ports | Addresses | Live hosts, open ports |
| 4 | Services | Open ports | Product, version, web URLs, certificates |
| 5 | Crawl | Web URLs | Pages, forms, parameters |
| 6 | Checks | Services, pages | Findings |
| 7 | Save | Findings | Assets, services, vulnerabilities |

Every stage saves as it goes, so a failure keeps earlier results.

## Profiles

| Profile | Stages | Checks |
|---|---|---|
| Discovery | 1-4, 7 | None |
| Quick | 1-4, 6-7 | Common ports; high and critical templates; passive checks |
| Full | 1-7 | All TCP ports; all safe templates; passive web checks |
| Web | 1-2, 4-7 on known web URLs | Crawl; web templates; injection tests if the target allows them |

Injection tests submit test values and can create data in the scanned application, so each target must allow them explicitly.

## Tool interface

Each tool has one adapter with the same three functions:

```python
class ToolAdapter(Protocol):
    name: str

    def build_command(self, inputs: StageInput, limits: Limits) -> list[str]: ...  # arguments only
    def parse_line(self, line: str) -> Any | None: ...  # ValueError: not understood
    def is_success(self, exit_code: int, stderr: str) -> bool: ...
```

Built in step 2.5. `ToolRun` in `scanner/tools/runner.py` is the only code that starts a program:

```python
run = ToolRun(adapter, StageInput(targets=('192.0.2.1',)), Limits(seconds=300))
for observation in run:  # arrives while the tool works, so save as you go
    ...
# ToolFailed is raised at the end if the tool did not finish properly; run.bad_lines counts unknown lines
```

In a stage, pass `tick=work.pulse`: it runs several times each second, reports that the scanner is alive, and raises an exception that stops the tool when the scan was cancelled or must pause. In loops without a tool, call `work.pulse()`. A long stage notes finished parts in `Work` and calls `work.save()`, so that after a crash only the last part is repeated.

Versions and checksums are in `scanner/tools/versions.toml`. `make tools` downloads them to `backend/.tools/`; `python scripts/install_tools.py naabu` downloads one. The Docker image contains them.

Rules for all adapters:

- Pass arguments as a list, never through a shell. The runner passes the targets on standard input and refuses a target among the arguments.
- Read JSON Lines output; check each line against a schema; count and report lines that fail.
- Set speed, concurrency and time limits on every run.
- Turn off update checks and uploads to vendor services.
- Pin the tool version, and test the adapter against recorded output of that version.

### Required Nuclei settings

| Setting | Reason |
|---|---|
| `-no-interactsh` | By default Nuclei uses public callback servers, which would reveal target details. Phase 6 uses our own server with `-interactsh-server` |
| `-disable-update-check` | Updates come only from verified rule packs |
| `-disable-unsigned-templates` | Only signed templates run. Own templates are signed by the project |
| No `-code`, `-file` or `-enable-self-contained` | Prevents templates from running local code, reading local files, or choosing their own targets |
| `-exclude-tags` with `dos`, `bruteforce`, `intrusive` | Excludes disruptive tests. The final list is reviewed against each template release |

### Naabu

| Choice | Reason |
|---|---|
| Connect mode (`-scan-type c`) | Needs no raw-socket privilege. This build needs no `libpcap` either |
| Only IP addresses, already checked against the scope | Naabu looks up nothing itself |
| Own list of common ports in `scanner/stages/ports.py` | Naabu's `-top-ports` list comes from Nmap data |
| `-port-state` | Reports refused connections, which close a service. Silence does not: the machine may be off |
| `-rate` with the speed of the target, two attempts for each port | Measured on 1 January 2027: Naabu never opened more connections per second than allowed |

An asset is created only for an open port, because a firewall may refuse connections for a whole network. A scan that could take more than three days is refused with the reason.

### httpx, tlsx and dnsx

| Choice | Reason |
|---|---|
| httpx and tlsx get an IP address and, for a website, its name as the `Host` header and SNI | They look up nothing, so only the address that was checked is contacted |
| Redirects are never followed | The new address may be excluded. A redirect shows up as the title, such as "302 Found" |
| tlsx has no speed option | Its threads wait between connections instead |
| dnsx always gets the DNS servers of this machine | Otherwise it asks public ones, which would learn the names |
| Subdomains come from `scanner/data/subdomains.txt` and from certificates | Nothing is asked from third parties |
| Names that get only addresses that random names get too are left out | Some domains answer for every name |
| Certificates of hosts that were found through a certificate are not searched for more names | It could go on for ever |

## AssetGuard's own checks

Two forms:

- **Rule files** in `rules/`, using the Nuclei template format, for request-and-match checks
- **Python checks** in `scanner/checks/`, for logic that needs several steps or comparison

```python
class Check(Protocol):
    id: str            # permanent, e.g. "AG-WEB-0001"; never reused
    title: str
    severity: Severity
    cwe: str | None
    intrusive: bool

    def run(self, context: CheckContext) -> Iterable[Finding]: ...
```

Checks send requests only through `context.http`, which applies scope and speed limits.

First set to write:

| Area | Checks |
|---|---|
| Web headers and cookies | Missing or weak security headers, insecure cookie attributes |
| TLS | Expired or mismatched certificate, old protocol versions |
| Exposure | Directory listing, backup files, version control folders, debug pages |
| Services | Databases and admin services reachable without a login |
| Injection | Reflected cross-site scripting; error-based and boolean-based SQL injection |
| Access | Permissive CORS, open redirect |

A check is accepted only with an original description and fix, a CWE where one applies, a vulnerable test case it must find, and a fixed test case it must not report.

## Confidence

| Level | Meaning |
|---|---|
| Confirmed | The response proves the problem |
| Likely | Strong evidence, but not proof |
| Potential | Based on a version number only. Vendors often fix a problem without changing the version |

Severity describes impact and confidence describes certainty; both are shown.

## From finding to vulnerability

A fingerprint identifies the same problem across scans:

```
sha256(fingerprint version | asset | protocol and port | check ID | normalised location | parameter)
```

Location is the URL path with changing values such as numeric IDs replaced. Query values, response text and dates are left out, because they differ between scans.

| Existing vulnerability | Action when seen again |
|---|---|
| None | Create with status `new` |
| Open | Update the last seen date |
| Fixed or closed | Reopen, record history and notify |
| Risk accepted | Update the last seen date; reopen if the acceptance has expired |
| Rejected (false positive) | Update the last seen date only |

**Not seeing a problem does not close it.** The host may have been down or the stage may have failed. The vulnerability shows "not seen in last scan" when the relevant check really ran. Only a successful retest verifies a fix.

## Retest

A retest runs only the original check at the original location. It starts when a [remediation task](../modules/remediation.md#workflow) reaches `verifying`, or when a permitted user requests it.

| Result | Next status |
|---|---|
| Problem found | `reopened` |
| Service reached, problem absent | `verified_fixed` |
| Service not reached | Unchanged; marked inconclusive and tried again later |

For vulnerabilities found by the scanner, this replaces today's automatic closing after 10 days. Manually reported ones keep the current workflow.

## Rule updates

1. A rule pack holds templates, own rules, CVE data and a manifest with checksums.
2. The pack is signed by the project. AssetGuard verifies the signature before unpacking.
3. A Super Admin installs it online or uploads it as a file.
4. The new pack is validated beside the old one, then activated. The previous pack is kept for rollback.

Each scan records the rule pack and tool versions it used, so results can be explained later.
