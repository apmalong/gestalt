# Check a chart you built by hand

`check()` takes any Altair chart, not only a Form's. It has Vega lay the chart out, measures where each label lands, and returns every layout rule the chart breaks; an empty list means it passes. [Layout check](../explanation/layout-check.md) explains the rules.

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`.

## Check it and read the result

Build the chart, then pass it to `check()`:

```{.python fails="on purpose"}
import altair as alt

gestalt.use_theme()
chart = alt.Chart(sales).mark_line().encode(x="month", y="Sales index", color="region")
chart
```

```python
(problem,) = gestalt.check(chart)
print(problem.rule, problem.items)
```

Each `Problem` names its `rule`, what it involves in `items`, what it `measured` against the `threshold`, and the `width` it was measured at. For legend order, `items` is the order the legend should take: the order the lines end, top to bottom.

## Fix it and check again

`check()` found one problem. Here the fix is the order it gave. Pass it as the color's `sort=`:

```python
chart = chart.encode(color=alt.Color("region", sort=list(problem.items)))
print(gestalt.check(chart))
chart
```

## Check at the widths it is shown at

A chart that fills its container is laid out again at each width it is shown at, and labels that fit on a desktop can collide on a phone. Pass the widths to check it at; the Forms use a phone's and a desktop's:

```python
filling = chart.properties(width="container", height=240)
print(gestalt.check(filling, widths=[390, 1280]))
```

`problem.width` says which width a problem was found at. A chart of fixed size is measured at its own size.
