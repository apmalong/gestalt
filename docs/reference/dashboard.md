::: gestalt.dashboard.dashboard
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`. `last_month` holds their sales index in the last month. `kpis` holds four KPIs, each with its actual value, its goal and the tops of its poor, fair and good ranges. The trend comes first, as the part that matters most:

```python
gestalt.dashboard(
    gestalt.lines(sales, x="month", y="Sales index", series="region", title="Sales index by month"),
    gestalt.bars(last_month, x="Sales index", y="region", title="Last month"),
    gestalt.bullet(kpis, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"]),
    title="Sales",
)
```

## Sections

A Dashboard given as a part is a Section: parts that belong together, under a heading a step smaller than the whole's. Each Section takes a row, and Sections sit twice as far apart as the parts inside them, 64px against 32px, so each reads as one group. A Form given beside Sections sits as far from them as they do from each other. Every title, the whole's, each Section's and each part's, starts on the Dashboard's left edge, however long the labels beside each chart:

```python
regions = gestalt.dashboard(
    gestalt.lines(sales, x="month", y="Sales index", series="region", title="Sales index by month"),
    gestalt.bars(last_month, x="Sales index", y="region", title="Last month"),
    title="Regions",
)
goals = gestalt.dashboard(
    gestalt.bullet(kpis, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"]),
    title="Goals",
)
gestalt.dashboard(regions, goals, title="Sales")
```

## Colors

A value keeps one color across the Dashboard, so a region read in the trend is found by the same color in every other part: the first part to color a value fixes its color, later parts follow, and Context gray stays gray. A Highlight follows too: a highlighted region takes the color the trend gave it. A value no earlier part colored keeps its own color, or takes the first palette color no other value has; the values of one Highlight keep one color together.

## Ranges

Parts of the same Form on the same fields, such as two line charts of the sales index, draw each axis over one range, the smallest that holds every one of theirs, dates included, so a trend over fewer months is drawn across the months of the longest, so their lines compare by position as small multiples do. Parts of different Forms keep their own ranges, and a bullet graph keeps a range for each of its rows.

## Refusals

`dashboard()` arranges only charts a Form or `dashboard()` drew, all for one background. It refuses, with a [`GestaltError`](gestalt-error.md) that says what to change:

- no parts
- a part no Form drew, such as a chart built with Altair alone; a Form's chart changed with Altair's own methods is still a part
- a Section inside a Section: Sections nest one level deep
- parts drawn for different backgrounds, light and dark
- more colored values of one field across the parts than the palette holds: five on a light background, six on a dark one
- values a part draws in one color, such as a Highlight of two regions, that a later part tells apart: put the part that tells them apart first
- a whole that fails `check()` at 390 and 1280px, with what `check()` found
