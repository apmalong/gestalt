::: gestalt.lines.lines
    options:
      heading_level: 1
      show_root_full_path: false

## Examples

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`. Each line is named at its end:

```python
gestalt.lines(sales, x="month", y="Sales index", series="region")
```

`highlight=` draws the series named in the Highlight and the rest in Context gray, thinner, underneath. Every line keeps its name:

```python
gestalt.lines(sales, x="month", y="Sales index", series="region", highlight="East")
```

Several series in Focus take the categorical colors in the order their lines end:

```python
gestalt.lines(sales, x="month", y="Sales index", series="region", highlight=["West", "East"])
```

`small_multiples=True` draws one compact row per series on shared scales, with each line's lowest, highest and last values marked:

```python
gestalt.lines(sales, x="month", y="Sales index", series="region", small_multiples=True)
```

`stores` holds eight stores' monthly sales index over a year: more series than the palette has colors. Asked for as one chart, they are drawn as small multiples instead, with a `FallbackWarning` that says why:

```python
gestalt.lines(stores, x="month", y="Sales index", series="store")
```
