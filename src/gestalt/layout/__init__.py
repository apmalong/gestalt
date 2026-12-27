"""Measure a chart's layout: where its labels and marks land once Vega has drawn it (ADR 0004).

Positions come from the Vega scenegraph that vl-convert computes, so no browser is needed.

A Panel is one plot area of a faceted or concatenated chart. Axis labels, ticks, titles and
headers are Furniture: not data, but they take up room between Panels.

The rest of gestalt imports from here, not from the modules inside.
"""

from gestalt.layout.drawing import UndrawableError, converted, scene, scene_and_width
from gestalt.layout.optimal import Line, banked_ratio, spread
from gestalt.layout.scenegraph import (
    FRAME,
    Label,
    View,
    around,
    frame_name,
    frames,
    furniture,
    labels,
    legends,
    panels,
    plot_area,
    series_of,
    shapes,
    views,
)
from gestalt.layout.spacing import (
    coverings,
    end_heights,
    gaps,
    gutter,
    inner_spacing,
    misalignment,
    neighbours,
    overlaps,
    strays,
)
from gestalt.layout.specs import (
    CONCATS,
    DEFAULT_WIDTH,
    FIT,
    at_width,
    background,
    facets,
    fills_container,
    fitted,
    plot_size,
    shared_ranges,
    value_colors,
)

__all__ = [
    "CONCATS",
    "DEFAULT_WIDTH",
    "FIT",
    "FRAME",
    "Label",
    "Line",
    "UndrawableError",
    "View",
    "around",
    "at_width",
    "background",
    "banked_ratio",
    "converted",
    "coverings",
    "end_heights",
    "facets",
    "fills_container",
    "fitted",
    "frame_name",
    "frames",
    "furniture",
    "gaps",
    "gutter",
    "inner_spacing",
    "labels",
    "legends",
    "misalignment",
    "neighbours",
    "overlaps",
    "panels",
    "plot_area",
    "plot_size",
    "scene",
    "scene_and_width",
    "series_of",
    "shapes",
    "shared_ranges",
    "spread",
    "strays",
    "value_colors",
    "views",
]
