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

_END, _LAST = "gestalt_end", "gestalt_last"


def named(lines: alt.Chart, series: str, colors: dict[Any, str]) -> alt.LayerChart:
    """``lines`` with each line named at its right end in place of its color legend, themed.

    Wilke, *Fundamentals of Data Visualization* (2019), ch. 20: a legend makes the reader look
    away and back; a name beside its line does not. Each name sits ``LABEL_GAP`` px right of its
    series' last point, vertically centred on it (the line-feature case of cartographic name
    placement; docs/research/layout.md section 7), and hangs outside the plot. Names that would
    collide move apart (``_moves``). Each is drawn in its line's color (``colors``, by series),
    made darker on light or lighter on dark until it reads as text: 4.5:1 against the background
    (ADR 0005).
    """
    background = BACKGROUND_COLORS[active_background()]
    color = lines.encoding.color.to_dict()
    drawn = lines.encode(color=alt.Color.from_dict({**color, "legend": None}))
    x, y = lines.encoding.x.to_dict(), lines.encoding.y.to_dict()
    names = _last_points(lines, x, y["field"], series)
    names.mark = alt.MarkDef(type="text", align="left", baseline="middle", dx=LABEL_GAP)
    names.encoding = alt.FacetedEncoding.from_dict(
        {
            "x": x,
            "y": y,
            "text": {"field": series, "type": "nominal"},
            "color": {
                "field": series,
                "type": "nominal",
                "scale": {
                    "domain": list(colors),
                    "range": [_readable(c, background) for c in colors.values()],
                },
                "legend": None,
            },
        }
    )
    moves = _moves(_layered(drawn, names).to_dict(), series)
    if any(moves.values()):
        # A Vega expression, evaluated for each name: its move in px, by its series.
        names.mark.dy = alt.ExprRef(f"({json.dumps(moves)})[datum[{json.dumps(series)}]] || 0")
    return _layered(drawn, names)


def _layered(drawn: alt.Chart, names: alt.Chart) -> alt.LayerChart:
    """The lines and their names as one themed chart; each layer keeps its own color scale."""
    layered: alt.LayerChart = alt.layer(drawn, names).resolve_scale(color="independent")
    return themed(layered)


def _last_points(chart: alt.Chart, x: dict[str, Any], y: str, series: str) -> alt.Chart:
    """``chart`` cut down to each series' last point: the rows at the x drawn farthest right
    that have a y. An ordinal x runs in its sort list's order."""
    value = f"datum[{json.dumps(x['field'])}]"
    sort = x.get("sort")
    if isinstance(sort, list):
        value = f"indexof({json.dumps(sort)}, {value})"
    farthest = alt.JoinAggregateFieldDef(op="max", field=_END, **{"as": _LAST})
    ends = (
        chart.transform_filter(f"isValid(datum[{json.dumps(y)}])")
        .transform_calculate(**{_END: value})
        .transform_joinaggregate([farthest], groupby=[series])
    )
    if x["type"] == "temporal":
        return ends.transform_filter(f"time(datum.{_END}) === time(datum.{_LAST})")
    return ends.transform_filter(f"datum.{_END} === datum.{_LAST}")


def _moves(spec: dict[str, Any], series: str) -> dict[str, float]:
    """How far to move each series' name, in px, so that no two names collide: vertically only,
    keeping their order, by the least total distance, ``LABEL_GAP`` apart and within the plot.

    Imhof, "Positioning names on maps" (1975), via Christensen, Marks & Shieber (1995): names must
    not overlap, and each stays as near its feature as the others allow. Vertical positions depend
    on the chart's height, not its width (Vega-Lite fixes the plot's height; a container width
    changes only its width), so one placement holds at every container width.
    """
    if spec.get("width") == "container":
        spec = {**spec, "width": layout.DEFAULT_WIDTH}
    root = layout.scene(spec)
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


def _readable(color: str, background: str) -> str:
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
