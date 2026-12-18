# Focus layers the chart instead of recoloring it

`gestalt.lines(..., highlight=values)` returns a layered chart: the context in a gray layer and the
Focus in a layer drawn on top of it. A color encoding (`alt.condition` or a scale mapping the focus
to the Highlight and the rest to Context gray) would be simpler and would fit inside any chart, but
Vega draws the series of one line mark in sorted order of the field, however they are colored: a
focus on "East" draws under a gray "Z" wherever they cross (checked with vl-convert: the SVG paths
came out gray, highlight, gray). Only a separate layer puts the Focus last.

## Consequences

- The result is an `alt.LayerChart`: the gray context, the Focus, and the End labels on top.
- The context layer keeps its lines apart by a `detail` encoding, since its color is a constant.
- Focus on hover, which this layering once also served, was dropped with `focus()` in milestone 5:
  End labels need fixed colors (ADR 0005).
