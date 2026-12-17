# Palettes are stored as colors, not Vega scheme names

Vega already ships viridis and the ColorBrewer schemes by name, so `alt.Scale(scheme="viridis")`
would be the obvious way to use them. gestalt instead stores each palette's colors as hex values in a
`Palette`, with its kind, background and source, and `Palette.scale()` hands Altair a plain
`range` of those colors (ramps blended with `interpolate="lab"`). A scheme name hides the colors
inside the renderer, where `check()` cannot inspect them, and Vega cannot express the
background-specific subsets and the derived dark diverging ramp of ADR 0001.
