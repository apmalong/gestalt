::: gestalt.bars.bars
    options:
      heading_level: 1
      show_root_full_path: false

## Examples

`last_month` holds five regions' sales index in one month, in the columns `region`, `month` and `Sales index`. Names down y draw horizontal bars, largest first, each from zero; `highlight=` keeps the Highlight for the bars named:

```python
gestalt.bars(last_month, x="Sales index", y="region", highlight="East")
```

`last_quarter` holds the same regions over three months, each month as text, such as "December 2026". A series draws one panel per month, the regions in one order in every panel, December in Focus:

```python
gestalt.bars(
    last_quarter,
    x="Sales index",
    y="region",
    series="month",
    highlight="December 2026",
    small_multiples=True,
)
```

`two_stores` holds two stores' monthly sales index over a year. Dates along x draw vertical bars in date order; as small multiples they become compact rows, one per store:

```python
gestalt.bars(two_stores, x="month", y="Sales index", series="store", small_multiples=True)
```
