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

## Stack two Forms

Each Form carries its theme, so it looks the same wherever it is shown, and Altair refuses a theme inside a stack of charts:

```python
bars = gestalt.bars(last_month, x="Sales index", y="region")
try:
    chart & bars
except TypeError as refused:
    print(refused)
```

Copy each Form without its theme, stack the copies, and let `use_theme()` theme the whole stack ([#104](https://github.com/apmalong/gestalt/issues/104) tracks removing this step):

```python
def without_theme(form_chart):
    copy = form_chart.copy()
    copy.config = alt.Undefined
    return copy


gestalt.use_theme()
stacked = without_theme(chart) & without_theme(bars)
print(gestalt.check(stacked, widths=[390, 1280]))
stacked
```

Side by side, with `|`, the same two fail `check()`: their panels are of different heights, so their edges do not line up. Stack them instead:

```python
side_by_side = without_theme(chart) | without_theme(bars)
print({problem.rule for problem in gestalt.check(side_by_side, widths=[390, 1280])})
```
