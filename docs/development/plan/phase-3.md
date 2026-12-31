# Phase 3: Vulnerability Scanning

For every rule or check, follow [writing scan rules](../../../.agents/skills/writing-scan-rules/SKILL.md) and the [licensing policy](../../legal/licensing-policy.md).

## 3.1 Vulnerability fields and fingerprint

**Build:** the new vulnerability fields in the database design. `scanner/normalize/fingerprint.py`, with a version number. Unique constraint when set.

**Tests:** same problem, different query values, IDs or host letter case: same fingerprint. Different port, parameter or check: different fingerprint. Fixed expected values, so an accidental change fails.

## 3.2 Saving findings

**Build:** `record_finding()` in `vulnerabilities`, following the table "From finding to vulnerability". Evidence is shortened and secrets removed before saving.

**Tests:** every row of that table; SEV-2; parallel saving; cookies, authorisation headers and common token formats never reach the database.

## 3.3 Own check framework

**Build:** `Check` protocol, automatic registration, and `CheckContext` with an HTTP client that applies scope, speed, size and redirect limits. A test helper that starts a small local server.

**Tests:** duplicate or badly formed ID refused; a failing check does not stop others and marks the stage partial; a request outside the scope is refused.

## 3.4 TLS, web and exposure checks

**Build:** all `AG-TLS`, `AG-WEB`, `AG-EXP` and `AG-SVC` rules from the [detection rules](../../product/rules.md#8-detection-rules).

**Tests:** each has a vulnerable and a fixed case; a site that answers 200 to every address gives no exposure finding.

## 3.5 Nuclei

**Build:** adapter with all required settings, severity and confidence mapping, and template selection for each profile. Convert template tags to weakness types, using `other` when unsure.

**Tests:** the command always contains the required safety settings; recorded output; templates needing code, local files or public callback servers do not run.

## 3.6 Crawling

**Build:** Katana adapter without a browser. Store URLs, forms and parameters. Limits on depth, pages and time. Never follow sign-out or delete links.

**Tests:** loops, calendars and very large sites stop at the limit; scope and exclusions hold.

## 3.7 Injection checks

**Build:** `AG-INJ` rules. Run only when the target allows it. Use harmless markers; never read, change or delete data.

**Tests:** a vulnerable and a fixed case for each; random or slow pages do not give a finding; nothing is sent when not allowed.

## 3.8 Triage, severity and deadlines

**Build:** triage page with bulk actions, severity change, false-positive decision, detail page with evidence, and deadline from the severity.

**Tests:** SEV and SLA rules; evidence hidden from roles without `vulnerabilities.view_evidence`; bulk actions check each record.

## 3.9 Rule packs

**Build:** pack format, signature check, validation, activation and rollback; upload page. Each scan stores its pack version.

**Tests:** unsigned, altered, oversized, path-escaping and incomplete packs are refused and the current pack stays active.

## 3.10 Detection measurements

**Build:** a test lab of vulnerable and clean open-source applications with a list of expected results, and `make benchmark`.

**Done when** detection and false-positive rates by category are recorded in `docs/product/detection-results.md`, including what was missed.
