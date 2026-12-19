# Put a series in Focus

When a chart is about some of its data, name it with `highlight=`. The Form draws what you name in the Highlight and the rest in Context gray, thinner and underneath, so the reader sees it first and keeps the rest to compare with ([ADR 0003](../adr/0003-focus-layers-the-chart-instead-of-recoloring-it.md)).

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`.

## One series

Name one value of the series column:

```python
gestalt.lines(sales, x="month", y="Sales index", series="region", highlight="East")
```

## Several series

Pass a list. The series in Focus take the categorical colors, in the order their lines end, and the rest stay gray:

```python
gestalt.lines(sales, x="month", y="Sales index", series="region", highlight=["West", "East"])
```

## Bars, dots and points

Every Form but `bullet` takes `highlight=`. With no series, it names the bars, rows or points themselves. `last_month` holds the five regions' sales index in one month:

```python
gestalt.bars(last_month, x="Sales index", y="region", highlight="North")
```

With a series, `highlight=` names values of the series, as in a line chart.

A value that is not in the column is refused, and the message lists the values you can pick from: see [Read a refusal or a FallbackWarning](refusals.md).
