---
name: building-charts
description: Use when adding or changing an AssetGuard dashboard, chart, statistic, trend, severity badge or colour, progress display or report figure, or when a dashboard number looks wrong.
---

# Building Charts

A chart answers one question and leads to an action. `docs/product/dashboard.md` lists every item (such as OV-5), its form, data and colours.

## Steps

1. Find the item's ID. If it is not listed, propose it with its question, form and role before building.
2. Write a selector that starts from what the user may see and returns plain data.
3. Test it against numbers worked out by hand, including zero, one record and a record on a date boundary.
4. Draw it with a component in `templates/components/charts/`. Extend a component rather than writing SVG in a page.
5. Link each number to its filtered list, and test that both counts match.
6. Look at the page at desktop and phone width, with no data, one record, large numbers and long names.

## Data shape

```python
def open_by_severity(user):
    """OV-5. Always five rows, in severity order, including zeros."""
    counts = dict(
        visible_vulnerabilities(user)
        .filter(status__in=OPEN_STATUSES)
        .values_list('severity')
        .annotate(total=Count('pk'))
    )
    return [
        {'key': key, 'label': label, 'value': counts.get(key, 0), 'url': f'?severity={key}&filter=open'}
        for key, label in Vulnerability.SEVERITY_CHOICES
    ]
```

## Which form

| Question | Form |
|---|---|
| How many now? | Number with change in words |
| Which is largest? | Horizontal bars |
| How is it changing? | Line |
| How much of a goal? | Meter |
| Exact values or many columns? | Table |

## Common mistakes

| Mistake | Correct |
|---|---|
| Using colour alone for severity | Name and colour |
| Drawing missing days as zero | Leave a gap |
| Percentage of 2 items | Show the count |
| Adding a chart library or CDN link | Use the components |
| Different definitions of "open" | `OPEN_STATUSES` (rule STA-4) |
| Pasting user text into SVG or script | Use template escaping and `json_script` |
