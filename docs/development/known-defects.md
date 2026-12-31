# Known Defects

Reviewed 31 December 2026. "Tested" means the defect was reproduced with a test. When a step fixes a defect, remove its row; the change stays in Git history and the changelog.

| # | Module | Defect | Fixed in step |
|---|---|---|---|
| 1 | assets, vulnerabilities, reports | Any signed-in user can view and change everything, including deleting assets (tested) | 1.4 |
| 2 | accounts | A user can set their profile email to another person's; that person then gets a server error when signing in by email (tested) | 1.2 |
| 3 | accounts | A user whose `status` is `inactive` can still sign in, because only `is_active` is checked (tested) | 1.2 |
| 4 | vulnerabilities, accounts, teams, notifications | Close, reopen, start progress, delete evidence, activate, deactivate, remove member and notification actions change data on GET | 1.5 |
| 5 | vulnerabilities | Any text is accepted as a status (tested) | 1.5 |
| 6 | audit | Nothing writes to the log, and the page fails with a server error for other roles (tested) | 1.6 |
| 7 | vulnerabilities | Evidence files have no type or size check, and are not served in production | 1.7 |
| 8 | vulnerabilities | "Retest Pending" in the menu shows every vulnerability, because its filter is not implemented (tested) | 1.8 |
| 9 | vulnerabilities | A critical vulnerability added from an asset page notifies nobody (tested) | 1.8 |
| 10 | vulnerabilities | The "open" filter leaves out `triaged` | 1.8 |
| 11 | dashboard | "Top Risky Assets" shows the five newest assets, not the riskiest | 1.10 |
| 12 | dashboard | States that all actions are logged, which is not true | 1.10 |
| 13 | all lists | No query uses `select_related` or `prefetch_related`; the asset list ran 49 queries for 11 assets (tested) | 1.8 |
| 14 | teams | Add and remove member fail with a server error when signed out (tested) | 1.4 |
| 15 | accounts, teams | "Deleted successfully" is never shown, because Django 4 and later do not call the overridden `delete()` on POST (tested for users) | 1.8 |
| 16 | settings | Security and notification options are saved but have no effect; Platform and General edit the same values | 1.9 |
| 17 | reports | The two PDF views repeat most of their code; CSV cells are not protected against formulas | 1.8 |
| 18 | assets, vulnerabilities | Yearly codes can clash when two records are created at once | 1.8 |
