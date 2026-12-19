::: gestalt.dots.dots
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`ratings` holds six cities' ratings over three years, in the columns `city`, `year` and `rating`. Cleveland's dot plot draws one dot per city and year on one scale that spans the data, the rows by their median:

```python
gestalt.dots(ratings, x="rating", y="city", series="year")
```
