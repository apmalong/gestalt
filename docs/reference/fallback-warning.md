::: gestalt.form.FallbackWarning
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`stores` holds eight stores' monthly sales index over a year, more series than the palette has colors, so `lines` draws small multiples and warns:

```python
gestalt.lines(stores, x="month", y="Sales index", series="store")
```
