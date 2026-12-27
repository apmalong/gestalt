# Read a refusal or a FallbackWarning

A Form checks the chart it builds before it returns it ([ADR 0006](../adr/0006-forms-verify-what-they-build-and-fall-back-with-a-warning.md)). When your data defeats it, the Form either draws a Fallback, another chart that passes, and warns with a `FallbackWarning`, or refuses with a [`GestaltError`](../reference/gestalt-error.md). Both messages say the same three things: what the Form does, what in your data stops it, and what to change.

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`.

## A refusal

A Form draws each row as one point, so it refuses data with two rows for the same point. Here each region's sales come in twice, once per channel:

```python
import pandas as pd

online, in_store = sales.assign(channel="online"), sales.assign(channel="store")
by_channel = pd.concat([online, in_store])
try:
    gestalt.lines(by_channel, x="month", y="Sales index", series="region")
except gestalt.GestaltError as refusal:
    print(refusal)
```

The message ends with the fix: aggregate first, to one row per month and region. An index is averaged:

```python
by_month = by_channel.groupby(["month", "region"], as_index=False)
averaged = by_month["Sales index"].mean()
gestalt.lines(averaged, x="month", y="Sales index", series="region")
```

Other refusals name:

- a column that is not in the data, listing the columns you can pick from;
- a column that should hold numbers;
- a column whose name holds a backslash, which Vega-Lite cannot read (any other name draws, dots and brackets included);
- a series column holding missing values;
- `highlight=` or `small_multiples=True` given without a series;
- a `highlight=` value that is not in the column, listing the values you can pick from:

```python
try:
    gestalt.lines(sales, x="month", y="Sales index", series="region", highlight="Midlands")
except gestalt.GestaltError as refusal:
    print(refusal)
```

## A FallbackWarning

`stores` holds eight stores' monthly sales index over a year: more series than the palette has colors, so a reader could not tell the lines apart. `lines` draws small multiples instead and warns:

```python
gestalt.lines(stores, x="month", y="Sales index", series="store")
```

The warning says why, and how to ask for what was drawn. Pass `small_multiples=True` to ask for it directly, with no warning:

```python
gestalt.lines(stores, x="month", y="Sales index", series="store", small_multiples=True)
```

Or fix the data: keep the stores the chart is about, no more than the palette has colors.

```python
north = stores[stores["store"].isin(["Leeds", "York", "Hull"])]
gestalt.lines(north, x="month", y="Sales index", series="store")
```

## Fail a test on a FallbackWarning

To make sure a chart in your code is the one you asked for, turn the warning into an error in your tests. With pytest, in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
filterwarnings = ["error::gestalt.FallbackWarning"]
```
