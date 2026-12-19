::: gestalt.slope.slope
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`years` holds each region's sales index in 2020 and 2025, in the columns `year`, `region` and `Sales index`. Each region is one line between the two years, named with its value at both ends; names that would collide move apart:

```python
gestalt.slope(years, x="year", y="Sales index", series="region")
```
