::: gestalt.scatter.scatter
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`cars` holds thirty cars' weight and fuel economy, ten from each of three makers, in the columns `maker`, `Weight (t)` and `mpg`. Open circles keep overlapping points visible, and each axis is a range frame from the data's lowest value to its highest:

```python
gestalt.scatter(cars, x="Weight (t)", y="mpg", series="maker")
```
