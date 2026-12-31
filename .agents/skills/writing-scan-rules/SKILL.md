---
name: writing-scan-rules
description: Use when creating or changing AssetGuard detection rules, AG- checks, Nuclei templates, scan tool adapters, fingerprints or severities, or when investigating a scanner false positive or missed vulnerability.
---

# Writing Scan Rules

A rule is ready when it finds a vulnerable case, stays silent on the fixed case, and cannot harm the target.

Read first: `docs/architecture/scanner-engine.md` (interfaces, required tool settings) and `docs/product/rules.md` section 8 (IDs).

## Choose the form

| Need | Form |
|---|---|
| One request and a pattern to match | Rule file in `rules/` |
| Several steps, comparison or state | Python check in `backend/scanner/checks/` |
| A community template already covers it | Enable the template; do not write another |

## Steps

1. Take the next free number and add the rule to section 8. Never reuse a number.
2. Write a vulnerable and a fixed local test server.
3. Write both tests, and see the vulnerable one fail.
4. Write the check, sending requests only through `context.http`.
5. Add false-positive cases: a site that answers 200 to everything, an error page, a redirect to sign-in, and the pattern appearing as ordinary text.
6. Complete the details below.

## Every rule has

ID, title, severity, confidence, CWE, plain description, impact, numbered fix steps, how to confirm the fix, public references, `intrusive` flag, and which request and response prove it.

Write all text yourself from public sources, and link them. Never use text, payload lists or results from a commercial scanner.

## Limits

- Prove the problem with the least effect: a harmless marker, never real data. Do not read, change or delete data.
- No denial of service, password guessing or persistent content.
- A version number alone is only "potential".
- Mark a rule `intrusive` if it submits values or could create data.

## Tool adapters

Pin the version. Save real output of that version from the test lab as a fixture. Test the exact command, including the safety settings, and test invalid and very large output.

## False positive or missed vulnerability

Reproduce it as a local test case first, then change the rule. If the fingerprint changes, raise its version and plan how existing vulnerabilities keep their history.
