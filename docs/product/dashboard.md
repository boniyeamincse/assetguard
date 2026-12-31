# Dashboards and Charts

Each dashboard answers "what needs my attention, and what do I do next?" Every number links to the filtered list behind it, and the list must show the same count.

## Dashboard for each role

| Role | First page | Question answered |
|---|---|---|
| Super Admin, Security | Overview | Where is our highest risk, and what is stuck? |
| Team leader | Team Board | Who has what, and what will miss its deadline? |
| Engineer | My Work | What do I fix next? |
| Project Owner | Overview, own assets | Are my systems getting safer? |
| Management Viewer | Overview, summary | Is risk going down, and are we meeting deadlines? |

## Overview

Filters in one row at the top: period (30 days, 90 days, 12 months), team and asset criticality. They apply to every item and are kept in the URL.

| ID | Item | Form | Data | Step |
|---|---|---|---|---|
| OV-1 | Open critical and high | Large number, change over the period | Open count (STA-4) | 1.10 |
| OV-2 | Overdue | Number, with the oldest item | SLA-5 | 1.10 |
| OV-3 | Fixed within the deadline | Percentage with a meter | Verified in the period, on time / all verified | 5.1 |
| OV-4 | Median time to fix | Number of days, change over the period | First seen to verified | 5.1 |
| OV-5 | Open by severity | Horizontal bars in severity order, count on each | Open count | 1.10 |
| OV-6 | Found and fixed | Two lines by week: found, verified fixed | Status history | 5.1 |
| OV-7 | Open over time | One line by day | Daily snapshot | 5.1 |
| OV-8 | Age of open items | Bars: 0-7, 8-30, 31-90, over 90 days | First seen | 1.10 |
| OV-9 | Highest-risk assets | Ranked bars, top 10 | RSK-1 | 1.10 |
| OV-10 | Running and recent scans | Table with state and progress | Scans | 2.10 |
| OV-11 | New since the last scan | Table: assets, services | Discovery changes | 2.10 |
| OV-12 | Exposure by service | Ranked bars, top 10 services | Open services | 2.10 |
| OV-13 | Weakness types | Ranked bars, top 10 CWE | Open count | 5.1 |

Order: OV-1 to OV-4 in one row; OV-5 and OV-9; OV-6 and OV-7; then the rest. On a phone, one column in the same order.

The profile card, application version and database name on today's dashboard are removed: they do not help anyone decide anything.

## Team Board

| ID | Item | Form | Step |
|---|---|---|---|
| TB-1 | Unassigned, blocked, overdue, waiting for review | Four numbers | 4.3 |
| TB-2 | Tasks by status | Board, with a list view | 4.3 |
| TB-3 | Open tasks per member | Horizontal bars, alphabetical, total on each | 4.3 |
| TB-4 | Due in the next 14 days | List by date | 4.3 |

TB-3 is for balancing work. It is alphabetical, not a ranking, and only that team's leaders and the Security Team see it.

## My Work

| ID | Item | Form | Step |
|---|---|---|---|
| MW-1 | Overdue, due this week, returned | Three numbers | 4.3 |
| MW-2 | Next tasks, in PRI-1 order | List with severity, asset, deadline and next action | 4.3 |

## Asset and scan pages

| ID | Item | Form | Step |
|---|---|---|---|
| AS-1 | Risk score and its parts | Number and severity bars | 1.10 |
| AS-2 | Open vulnerabilities over time | Line | 5.1 |
| SC-1 | Scan progress | Stage list with a progress bar | 2.10 |
| SC-2 | Compared with the previous scan | Three numbers: new, fixed, remaining | 5.4 |

## Colour

The current severity colours fail an accessibility check: orange and red are hard to tell apart, as are green and yellow for people with colour-blindness. Green for "low" also suggests "safe". Severity is an ordered scale, so it uses one hue from dark to light:

| Severity | Colour | Text on it |
|---|---|---|
| Critical | `#6b1414` | White |
| High | `#a61b1b` | White |
| Medium | `#d3432f` | White |
| Low | `#f08c7d` | `#191919` |
| Informational | `#64748b` | White |

Checked by script: the four reds are clearly separated steps on white, and all badge text has a contrast of at least 4.5:1.

| Use | Colour |
|---|---|
| Single series, ranked bars | `#257de0` |
| Two series, such as found and fixed | `#f47230`, `#00b894`, with a direct label on each line |
| Context, previous period | `#94a3b8` |

Define these once as CSS variables in `static/css/tokens.css`.

## Chart rules

- Show severity with its name, never colour alone.
- One vertical axis per chart. Bars start at zero.
- No pie, donut, gauge, radar, 3D chart or animated counter.
- Direction is written in words, such as "12 fewer than last month". For vulnerabilities, fewer is better.
- Each chart has a title that states the measure, a tooltip that also works by keyboard, and a "View as table" option.
- Show the time of the data. Never draw missing days as zero; leave a gap.
- With no data, say why and what to do: "No scans yet. Add a target."
- With fewer than 5 fixed items, show the count instead of a percentage or median.

## How charts are built

Django selectors return plain data; template components in `templates/components/charts/` draw SVG on the server. One small script adds tooltips. No chart library or frontend build is needed, and charts work offline and in PDF reports.

| Component | Used by |
|---|---|
| `stat.html` | Numbers |
| `bars.html` | OV-5, OV-8, OV-9, OV-12, OV-13, TB-3 |
| `line.html` | OV-6, OV-7, AS-2 |
| `meter.html` | OV-3 |
| `progress.html` | SC-1 |

## Daily snapshot

Past totals cannot be rebuilt reliably later, so step 1.10 starts saving them immediately, before the trend charts exist.

`dashboard_dailysnapshot`: `date`, `team` (optional), `severity`, `open_count`, `overdue_count`, `new_count`, `verified_count`, `accepted_count`. Unique on date, team and severity. Running the job twice for a day gives the same result.

## Performance

Overview runs at most 15 queries, whatever the amount of data. A test enforces this.
