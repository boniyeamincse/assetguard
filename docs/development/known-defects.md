# Known Defects

Reviewed 31 December 2026. "Tested" means the defect was reproduced with a test. When a step fixes a defect, remove its row; the change stays in Git history and the changelog.

| # | Module | Defect | Fixed in step |
|---|---|---|---|
| 7 | vulnerabilities | Evidence files still lack type and size validation, randomized names and soft deletion | 1.7 |
| 8 | vulnerabilities | "Retest Pending" in the menu shows every vulnerability, because its filter is not implemented (tested) | 1.8 |
| 10 | vulnerabilities | The "open" filter leaves out `triaged` | 1.8 |
| 11 | dashboard | "Top Risky Assets" shows the five newest assets, not the riskiest | 1.10 |
| 13 | all lists | Team and report lists still run extra queries for each record. The asset list does not (tested) | 1.8 |
| 16 | settings | Security and notification options are saved but have no effect; Platform and General edit the same values | 1.9 |
| 17 | reports | The two PDF views repeat most of their code; CSV cells are not protected against formulas | 1.8 |
| 18 | assets, vulnerabilities | Yearly codes can clash when two records are created at once | 1.8 |
| 19 | all pages | The top bar always says "Dashboard", because a block inside an included template cannot be replaced (seen) | 1.10 |
