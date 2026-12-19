::: gestalt.histogram.histogram
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`trips` holds three hundred and sixty bus trips' durations, in the column `Trip (min)`. The bins touch, their width set by the Freedman–Diaconis rule and rounded to a round number:

```python
gestalt.histogram(trips, x="Trip (min)")
```
