# Use the dark theme

A chart cannot follow the dark-mode setting of the page it sits on, so you choose its background when you make it.

`sales` holds five regions' monthly sales index over two years, in the columns `month`, `region` and `Sales index`.

## Turn it on

Call `use_theme(dark=True)` before you make the chart:

```python
gestalt.use_theme(dark=True)
gestalt.lines(sales, x="month", y="Sales index", series="region")
```

Every color changes with the background: the categorical colors, the Highlight and Context gray each have a dark version, checked against the dark background as the light ones are against the light ([Color](../explanation/color.md)). Call `use_theme()` to go back to light.

## Make the chart after choosing

A Form keeps the theme that was on when it made the chart, so the chart looks the same in a notebook, a saved file or a web page. A chart made before you switch keeps its old background:

```python
gestalt.use_theme()
light = gestalt.lines(sales, x="month", y="Sales index", series="region")
gestalt.use_theme(dark=True)
dark = gestalt.lines(sales, x="month", y="Sales index", series="region")
print(light.to_dict()["config"]["background"], dark.to_dict()["config"]["background"])
```

A chart you build with Altair alone takes whichever theme is on when it is drawn or saved.

## Serve both

A site with a light and a dark mode needs both charts. Make one under each theme, as above, and show the one that matches the page; this site does the same for every chart on it.
