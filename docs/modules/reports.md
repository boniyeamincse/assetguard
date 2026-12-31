# Reports

## In short

Reports turns the current information into documents to share.

## Who uses it

| Person | What they do |
|---|---|
| Management Viewer | Reads the executive summary |
| Security Team | Creates technical reports |
| Project Owner and team leader | Report on their own assets or team |

## Example

Before a monthly meeting, a manager downloads a two-page summary: risk went down, 4 critical problems remain, and 1 is overdue. The numbers match the dashboard.

## Information it keeps

- **Nothing of its own:** reports are created from the other modules

## Pages

| Page | Purpose |
|---|---|
| Reports | `/reports/` |
| Executive, technical and asset reports | PDF |
| Vulnerability list | CSV |

## Rules

- ACC-4: a report contains only what its creator may see. See [Access rules](../product/rules.md#1-access-rules)
- Numbers use the same definitions as the pages
- CSV cells cannot run formulas

## Works with

- **[dashboard](dashboard.md):** shares its measures and charts
- **[vulnerabilities](vulnerabilities.md):** provides the details
- **[scans](scans.md):** provides comparisons

## Progress

PDF and CSV exports include only records the viewer can see. Each successful export goes into the activity log. See defect 17 in [known defects](../development/known-defects.md). Improved in step 1.8 in [phase 1](../development/plan/phase-1.md) and step 5.4 in [phases 5 and 6](../development/plan/phase-5-6.md).
