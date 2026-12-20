::: gestalt.form.BankingWarning
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`sales` holds five regions' monthly sales index over two years. South's alone, drawn 300px tall at a phone's width, is far taller than its arc-length banking, so `lines` warns and gives the height that banks it:

```python
south = sales[sales.region == "South"]
gestalt.lines(south, x="month", y="Sales index")
```

Drawn at that height, its slopes read as the data has them:

```python
gestalt.lines(south, x="month", y="Sales index").properties(height=107)
```
