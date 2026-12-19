::: gestalt.lines.lines
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`.

```python
gestalt.lines(sales, x="month", y="Sales index", series="region")
```
