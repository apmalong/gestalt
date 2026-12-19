# Draw small multiples

Small multiples draw the same chart once per series, on shared scales, so the panels compare by position (Tufte, *Envisioning Information*, 1990). Use them when there are too many series to tell apart by color, or when each series needs its own look.

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`.

## One row per series

Pass `small_multiples=True` with `series=`. `lines` draws one compact row per series, in the order the lines end, with each row's lowest, highest and last values marked ([ADR 0007](../adr/0007-sparklines-are-small-multiples-of-lines-on-a-shared-scale.md)):

```python
gestalt.lines(sales, x="month", y="Sales index", series="region", small_multiples=True)
```

Put a few rows in Focus with `highlight=`, as on a single chart:

```python
gestalt.lines(
    sales, x="month", y="Sales index", series="region", small_multiples=True, highlight="East"
)
```

## One series as a sparkline

Without `series=`, `small_multiples=True` draws the whole column as a single row:

```python
north = sales[sales["region"] == "North"]
gestalt.lines(north, x="month", y="Sales index", small_multiples=True)
```

## Other Forms

`bars`, `dots`, `scatter` and `histogram` take `small_multiples=True` too. `two_stores` holds two stores' monthly sales index over a year:

```python
gestalt.bars(two_stores, x="month", y="Sales index", series="store", small_multiples=True)
```

## When the Form draws them for you

A line chart with more series than the palette has colors is drawn as small multiples anyway, with a `FallbackWarning`. Pass `small_multiples=True` to ask for them and silence the warning: see [Read a refusal or a FallbackWarning](refusals.md).
