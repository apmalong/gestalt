---
starting_theme: altair
---

# Your first gestalt chart

In this tutorial you draw a year of sales for four regions as a line chart: first with Altair alone, then with gestalt's theme, then with a gestalt Form. Along the way you read what `check()` says about each chart, and you look at the result the way a color-blind reader sees it.

You need Python 3.12 or newer and a notebook, such as Jupyter or VS Code's. Run each block in a cell, in order: each one uses what the blocks before it made.

## Install gestalt

Install gestalt from GitHub, with pip or uv:

```sh
pip install git+https://github.com/apmalong/gestalt
```

This brings Altair, pandas and the rest of what gestalt needs.

## Make the data

Import Altair, pandas and gestalt, and build a table with one row per region per month:

```python
import altair as alt
import pandas as pd

import gestalt

months = pd.date_range("2025-01-01", periods=12, freq="MS")
trend = {"North": 4, "South": -1, "East": 2, "West": 1}
sales = pd.DataFrame(
    {"month": month, "region": region, "sales": 100 + step * i + 3 * (i % 3)}
    for region, step in trend.items()
    for i, month in enumerate(months)
)
print(sales.head())
```

## Draw it with Altair

Draw one line per region with Altair alone:

```{.python fails="on purpose"}
chart = alt.Chart(sales).mark_line().encode(x="month", y="sales", color="region")
chart
```

This is Altair's own look. The line under the chart is what `gestalt.check()` says about it: there is a problem with the legend's order. You will read it properly in a moment.

## Turn on gestalt's theme

Turn on gestalt's theme, then show the same chart again:

```{.python fails="on purpose"}
gestalt.use_theme()
chart
```

Nothing in `chart` changed: the theme is applied when a chart is drawn. The lines now take gestalt's colors, which color-blind readers can tell apart, and the grid and the Furniture (axes, labels, titles) step back so the data comes first. [Principles](../explanation/principles.md) gives the reasons behind each default.

On a dark notebook, call `gestalt.use_theme(dark=True)` instead.

## Read what check() says

The theme changes how the chart looks, not what it says. Ask `check()` what is still wrong:

```python
for problem in gestalt.check(chart):
    print(problem)
```

Each `Problem` names its `rule` and what it measured. Here the rule is `legend order`, and `items` gives the order the legend should take: the order the lines end in, top to bottom. Altair sorts the legend alphabetically, so a reader matching colors from the legend to the lines has to search. [Layout check](../explanation/layout-check.md#a-legend-in-the-order-of-the-lines) explains this rule and the others.

## Let a Form draw it

A Form builds the whole chart from your DataFrame and the names of its columns. Draw the same data with `gestalt.lines()`:

```python
chart = gestalt.lines(sales, "month", "sales", series="region")
chart
```

Each line is named at its end by an End label, so there is no legend to search, and `check()` finds no problems. The result is an ordinary Altair chart: you can keep changing it with Altair's own methods.

## Bring one region forward

When the chart is about one region, name it with `highlight=`:

```python
gestalt.lines(sales, "month", "sales", series="region", highlight="North")
```

North takes the Highlight color, and the other regions step back into Context gray, so the reader sees North first and still has the others to compare it with.

## See it as a color-blind reader does

About one man in twelve of European descent has a red-green color-vision deficiency ([Birch, 2012](https://doi.org/10.1364/JOSAA.29.000313)). Your browser can show you what they see:

1. Save the chart without `highlight=` as a web page with `gestalt.lines(sales, "month", "sales", series="region").save("sales.html")`, and open `sales.html` in Chrome or Edge. Or stay on this page: its charts work the same way.
2. Open the developer tools (F12), open the menu **⋮**, then **More tools** and **Rendering**.
3. Under **Emulate vision deficiencies**, pick **Protanopia**, then **Deuteranopia**, then **Tritanopia**.

The four regions stay distinct under each. In Firefox, the **Accessibility** tab of the developer tools has the same choices under **Simulate**.

You do not need to check this by eye each time: gestalt ships only palettes that `check()` passes, and `check()` holds every pair of a categorical palette's colors at least 10 apart under each of these deficiencies. With more series, Altair's own colors do not hold up: under protanopia two of its ten become almost the same. [Color](../explanation/color.md) shows the measurements.

## What you did

You drew a chart with Altair, turned on gestalt's theme, read a `check()` result, let `gestalt.lines()` draw a chart that passes it, put one series in focus, and looked at the result as a color-blind reader does.

Next:

- The [how-to guides](../how-to/index.md) each do one task, such as drawing small multiples or composing charts.
- The [reference](../reference/lines.md) describes every Form and its options.
