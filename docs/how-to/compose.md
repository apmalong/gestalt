# Keep composing a Form with Altair

A Form returns an ordinary Altair chart: change it with Altair's own methods. gestalt vouches only for the chart a Form returns, so `check()` what you change ([ADR 0006](../adr/0006-forms-verify-what-they-build-and-fall-back-with-a-warning.md)).

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`. `last_month` holds their sales index in the last month.

## Change it, then check it

Make it taller, then check it at a phone's and a desktop's width, as the Forms are:

```python
import altair as alt
import pandas as pd

chart = gestalt.lines(sales, x="month", y="Sales index", series="region")
taller = chart.properties(height=320)
print(gestalt.check(taller, widths=[390, 1280]))
taller
```

An empty list means it still passes. If it does not, each `Problem` says what to change: see [Check a chart you built by hand](check-a-chart.md).

## Add a layer

Add marks of your own with `+`, such as a dashed rule at the index's base of 100:

```python
hundred = pd.DataFrame({"Sales index": [100]})
base = alt.Chart(hundred).mark_rule(strokeDash=[4, 4])
with_base = chart + base.encode(y="Sales index")
print(gestalt.check(with_base, widths=[390, 1280]))
with_base
```

A Form's chart holds only the columns it draws ([ADR 0015](../adr/0015-a-form-keeps-only-the-columns-it-draws.md)). To draw another column of your table, add it as a layer with its own data, as above.

## Show two Forms together

Altair's own `&` and `|` refuse a Form, because each Form carries its theme so it looks the same wherever it is shown:

```python
bars = gestalt.bars(last_month, x="Sales index", y="region")
try:
    chart & bars
except TypeError as refused:
    print(refused)
```

Give the Forms to [`dashboard()`](../reference/dashboard.md) instead, most important first. It stacks them into one chart that carries the theme once, and checks the whole:

```python
gestalt.dashboard(chart, bars)
```
