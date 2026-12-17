# Focus layers the chart instead of recoloring it

`gestalt.focus(chart, field, values)` returns a layered chart: the context in a gray layer and the
Focus in a layer drawn on top of it. A color encoding (`alt.condition` or a scale mapping the focus
to the Highlight and the rest to Context gray) would be simpler and would fit inside any chart, but
Vega draws the series of one line mark in sorted order of the field, however they are colored: a
focus on "East" draws under a gray "Z" wherever they cross (checked with vl-convert: the SVG paths
came out gray, highlight, gray). Only a separate layer puts the Focus last. Interactive focus
(`on="hover"`) adds a third layer, filtered by the pointer selection, for the same reason.

## Consequences

- `focus()` accepts one unlayered, unfaceted chart of lines, points or unstacked bars, and raises
  `ValueError` for anything else, because it has to rebuild that chart as layers.
- The result is an `alt.LayerChart`, not the chart that went in.
