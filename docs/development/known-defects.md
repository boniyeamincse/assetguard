# Known Defects

Reviewed 31 December 2026. "Tested" means the defect was reproduced with a test. When a step fixes a defect, remove its row; the change stays in Git history and the changelog.

| # | Module | Defect | Fixed in step |
|---|---|---|---|
| 11 | dashboard | "Top Risky Assets" shows the five newest assets, not the riskiest | 1.10 |
| 16 | settings | Security and notification options are saved but have no effect; Platform and General edit the same values | 1.9 |
| 19 | all pages | The top bar always says "Dashboard", because a block inside an included template cannot be replaced (seen) | 1.10 |
