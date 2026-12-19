::: gestalt.histogram.histogram
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`trips` holds three hundred and sixty bus trips' durations, in the column `Trip (min)`. The bins touch, their width set by the Freedman–Diaconis rule and rounded to the nearest 1, 2 or 5 times a power of ten:

```python
gestalt.histogram(trips, x="Trip (min)")
```
