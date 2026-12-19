# check

::: gestalt.check.check
    options:
      heading_level: 2
      show_root_full_path: false

::: gestalt.check.Problem
    options:
      heading_level: 2
      show_root_full_path: false

## Example

A Form's chart passes, so `check()` returns no problems:

```python
print(gestalt.check(gestalt.lines(sales, x="month", y="Sales index", series="region")))
```
