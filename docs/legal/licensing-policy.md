# Licensing Policy

AssetGuard is open-source software under the [MIT License](../../LICENSE). This policy keeps it free of code the project has no right to use.

This is a working policy, not legal advice. Have a qualified lawyer review it before a commercial release.

## The rule

Every line in the project must be one of these:

1. Written by a contributor for AssetGuard
2. Taken from an open-source project whose license permits it, with its notices kept

If the origin or license is unclear, do not use it.

## Commercial products

Acunetix and similar scanners are commercial products. AssetGuard may offer the same general type of function, but contributors must not:

- Copy, decompile or extract their code, rules, payloads or data
- Use leaked or cracked copies
- Copy their vulnerability descriptions, documentation, reports or check identifiers
- Copy their screens, icons, logos or distinctive design
- Use their trial output to build rules; product terms may forbid this
- Use their names in AssetGuard's name, or suggest a connection with them

Contributors who have had access to a competitor's confidential code must not work on the matching part of AssetGuard.

Use public sources instead: vendor advisories, CVE records, CWE, OWASP guides, protocol standards and our own test lab. Write descriptions in your own words and link the source.

## Which licenses are accepted

| License | Decision |
|---|---|
| MIT, BSD, ISC, Apache-2.0, PostgreSQL, 0BSD, PSF | Accepted; keep notices |
| MPL-2.0, LGPL | Maintainer review. Usually acceptable as an unmodified library |
| SIL OFL, CC BY (fonts, icons, text) | Accepted with attribution |
| GPL, AGPL | Not in AssetGuard's code. A separate program needs maintainer review |
| Nmap Public Source License, SSPL, BUSL, "non-commercial" or custom terms | Not accepted |
| No license | Not accepted; public code without a license is not open source |

Operating-system packages in the Docker images, some of them GPL, remain separate programs under their own licenses. Published images must meet those terms, including any offer of source code.

## Current components to review

| Component | License | Action |
|---|---|---|
| Django | BSD-3-Clause | None |
| `psycopg`, `psycopg-binary` 3.3.11 | LGPL-3.0-only | Reviewed 2026-12-31: used as an unmodified, separately installed library that users can replace. Keep its license file in images |
| `procrastinate` 3.12.0 | MIT | Reviewed 2026-12-31: the job queue. It brings `attrs` and `croniter` (MIT), `python-dateutil` (Apache-2.0 and BSD-3-Clause), `tzdata` (Apache-2.0) and `psycopg-pool` |
| `psycopg-pool` 3.3.4 | LGPL-3.0-only | Reviewed 2026-12-31: same authors, terms and use as `psycopg` above |
| `pillow` 12.2.0 | MIT-CMU | Reviewed 2026-12-31: a permissive license like MIT. Keep its license file in images |
| Caddy | Apache-2.0 | Add notice when bundled |
| Bootstrap 5.3.0, with Popper 2.11.8 | MIT | Bundled; notice added |
| Font Awesome Free 6.4.0 | MIT, OFL and CC BY 4.0 by part | Bundled; notice and attribution added |
| Inter font 5.2.5 | OFL | Bundled; notice added |
| htmx 2.0.8 | 0BSD | Bundled; notice added |

Scanner tools and their licenses are listed in the [scanner engine](../architecture/scanner-engine.md#bundled-tools) document. The other licenses above must be confirmed from the exact version bundled.

The Docker image contains Naabu, httpx, tlsx and dnsx (all MIT), each built from many Go libraries. The owner decided on 1 January 2027 that AssetGuard is for private use, so those libraries were not reviewed. Review them before an image is ever published; `go version -m` on a program lists them.

Data has terms too. Record the source and terms of CVE, CWE, KEV and EPSS data before shipping it in a rule pack.

## Adding a component

1. Read the license file of the exact version, not only the repository label.
2. Check what it includes: libraries, data files, wordlists and templates.
3. Pin the version and checksum.
4. Add its name, version, source and license text to `THIRD_PARTY_NOTICES.md`.
5. Explain in the pull request why it is needed.

## Checks for each release

- CI fails when a dependency has a license that is not accepted or not known.
- The release contains `LICENSE`, `THIRD_PARTY_NOTICES.md` and a CycloneDX software bill of materials for each image.
- Contributors sign off commits under the [Developer Certificate of Origin](https://developercertificate.org/), confirming they have the right to submit the work.

The license check runs in CI (`backend/scripts/check_licenses.py`) and covers Python packages. The other two are not in place yet.

## If someone reports a problem

Contact the maintainers privately. The affected code is removed from new releases while the claim is checked, and the outcome is recorded.
