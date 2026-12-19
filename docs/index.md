# gestalt

gestalt builds [Altair](https://altair-viz.github.io/) (Vega-Lite) charts whose defaults follow the research of Edward Tufte, Stephen Few, Colin Ware, Cleveland & McGill and others. Say what chart you want; a gestalt Form builds it from your DataFrame, checks it, and returns an ordinary Altair chart.

```python
gestalt.lines(sales, x="month", y="Sales index", series="region")
```

The site follows [Diátaxis](https://diataxis.fr/):

- **[Tutorials](tutorials/index.md)** teach gestalt by building a first chart.
- **[How-to guides](how-to/index.md)** do one task each.
- **[Reference](reference/lines.md)** describes every Form and function.
- **[Explanation](explanation/index.md)** gives the principles and decisions behind the defaults.
