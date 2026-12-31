# Scanner

## In short

The scanner is the engine behind the pages. It contacts approved targets, finds what is there, and checks for problems.

## Who uses it

| Person | What they do |
|---|---|
| Nobody directly | People use the [scans](scans.md) pages; the engine works in the background |

## Example

For `shop.example.com` the scanner finds the address, checks which ports are open, recognises a web server, visits its pages and tests them. Each problem is saved with proof.

## Information it keeps

- **Nothing of its own:** results are saved through the assets, scans and vulnerabilities modules

## Pages

| Page | Purpose |
|---|---|
| None | The engine has no pages |

## Rules

- [Scanning](../product/rules.md#7-scanning)
- [Detection rules](../product/rules.md#8-detection-rules)
- [Staying in scope](../security/scanner-security.md#staying-in-scope)
- [Which code may be used](../legal/licensing-policy.md)

## Works with

- **[scans](scans.md):** provides the job
- **[assets](assets.md):** receives hosts and services
- **[vulnerabilities](vulnerabilities.md):** receives findings

## Progress

The scope check (`backend/scanner/scope/`) was built in step 2.2. The orchestrator (`backend/scanner/orchestrator/`) was built in step 2.4. The tool runner (`backend/scanner/tools/`) was built in step 2.5. Finding machines and open ports (`backend/scanner/stages/`) was built in step 2.7, and subdomains, websites and certificates in step 2.8. Cancelling and continuing inside a stage was built in step 2.9. Next: [phase 3](../development/plan/phase-3.md). Full design: [scanner engine](../architecture/scanner-engine.md).
