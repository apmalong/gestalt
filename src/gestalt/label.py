"""End labels: name each line where it ends, in place of a legend (Wilke, ch. 20; ADR 0005)."""

import json
from typing import Any

import altair as alt
from coloraide import Color

from gestalt import layout
from gestalt.check import MIN_TEXT_CONTRAST
from gestalt.palettes import BACKGROUND_COLORS
from gestalt.theme import SPACING, active_background, themed

LABEL_GAP = SPACING[0]
"""Space between a line's last point and its name, in px: the smallest step of the Spacing scale,
so the name groups with its own line (proximity: Kubovy, Holcombe & Wagemans, 1998, via
Wagemans et al., 2012; ADR 0004). No source measures a best distance (docs/research/layout.md)."""

LAST = "gestalt_last"
"""The data column that marks each line's last point, which ``with_end_labels`` names."""


def with_end_labels(
    drawn: list[alt.Chart], points: alt.Chart, series: str, colors: dict[Any, str]
) -> alt.LayerChart:
    """The ``drawn`` layers with each series of ``points`` named at the right end of its line.
    ``points`` holds every series, its data marking each line's last point in a ``LAST`` column.

    Wilke, *Fundamentals of Data Visualization* (2019), ch. 20: a legend makes the reader look
    away and back; a name beside its line does not. Each name sits ``LABEL_GAP`` px right of its
    series' last point, vertically centred on it (the line-feature case of cartographic name
    placement; docs/research/layout.md section 7), and hangs outside the plot. Names that would
    collide move apart (``_moves``). Each is drawn in its line's color (``colors``, by series),
    made darker on light or lighter on dark until it reads as text: 4.5:1 against the background
    (ADR 0005).
    """
    background = BACKGROUND_COLORS[active_background()]
    names = points.transform_filter(f"datum.{LAST}")
    names.mark = alt.MarkDef(type="text", align="left", baseline="middle", dx=LABEL_GAP)
    names.encoding = alt.FacetedEncoding.from_dict(
        {
            "x": points.encoding.x.to_dict(),
            "y": points.encoding.y.to_dict(),
            "text": {"field": series, "type": "nominal"},
            "color": {
                "field": series,
                "type": "nominal",
                "scale": {
                    "domain": list(colors),
                    "range": [readable(c, background) for c in colors.values()],
                },
                "legend": None,
            },
        }
    )
    nudge(names, drawn, series)
    return _layered(drawn, names)


def nudge(names: alt.Chart, drawn: list[alt.Chart], series: str) -> dict[str, float]:
    """Move the ``names``, a text layer naming each series, apart wherever they would collide
    (``_moves``), measured over the ``drawn`` layers in the theme the chart will carry, whose font
    sets the names' heights. Returns each series' move in px, by its name as Vega writes it."""
    shifts = _moves(themed(_layered(drawn, names)).to_dict(), series)
    if any(shifts.values()):
        names.mark.dy = alt.ExprRef(shift(shifts, series))
    return shifts


def shift(shifts: dict[str, float], series: str) -> str:
    """A Vega expression, evaluated for each datum: its series' move in px, 0 if none."""
    return f"({json.dumps(shifts)})[datum[{json.dumps(series)}]] || 0"


def _layered(drawn: list[alt.Chart], names: alt.Chart) -> alt.LayerChart:
    """The lines and their names as one chart; each layer keeps its own color scale."""
    layered: alt.LayerChart = alt.layer(*drawn, names).resolve_scale(color="independent")
    return layered


def _moves(spec: dict[str, Any], series: str) -> dict[str, float]:
    """How far to move each series' name, in px, so that no two names collide: vertically only,
    keeping their order, by the least total distance, ``LABEL_GAP`` apart and within the plot.

    Imhof, "Positioning names on maps" (1975), via Christensen, Marks & Shieber (1995): names must
    not overlap, and each stays as near its feature as the others allow. Vertical positions depend
    on the chart's height, not its width (Vega-Lite fixes the plot's height; a container width
    changes only its width), so one placement holds at every container width.
    """
    root = layout.scene(layout.at_width(spec, layout.DEFAULT_WIDTH))
    found = sorted(
        (n.box.middle, n.text, n.box.height, name)
        for n in layout.labels(root)
        if (name := layout.series_of(n.fields, {series})) is not None
    )
    plot = layout.plot_area(root)
    placed = layout.spread(
        [middle for middle, _, _, _ in found],
        [height for _, _, height, _ in found],
        LABEL_GAP,
        plot.y1,
        plot.y2,
    )
    return {name: round(new - old, 1) for (old, _, _, name), new in zip(found, placed, strict=True)}


def readable(color: str, background: str) -> str:
    """``color`` with its lightness moved away from ``background`` just far enough to stand
    4.5:1 against it as text; a color that already does is returned as it is (ADR 0005)."""
    if Color(color).contrast(background, method="wcag21") >= MIN_TEXT_CONTRAST:
        return color
    lab = Color(color).convert("lab")
    lightness = float(lab["lightness"])
    on_light = float(Color(background).convert("lab")["lightness"]) > 50
    near, far = (lightness, 0.0) if on_light else (lightness, 100.0)
    for _ in range(30):  # halve the interval until it is far below a visible step
        middle = (near + far) / 2
        if _shade(lab, middle).contrast(background, method="wcag21") >= MIN_TEXT_CONTRAST:
            far = middle
        else:
            near = middle
    return _shade(lab, far).to_string(hex=True)


def _shade(lab: Color, lightness: float) -> Color:
    """The color at ``lightness``, as the hex it will be written in: judged after rounding."""
    srgb = lab.clone().set("lightness", lightness).convert("srgb").fit()
    return Color(srgb.to_string(hex=True))
