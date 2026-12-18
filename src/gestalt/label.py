"""Direct labels: name each line where it ends, in place of a legend (Wilke, ch. 20; ADR 0005)."""

import json
from typing import Any, Literal

import altair as alt
from coloraide import Color

from gestalt import layout
from gestalt.check import MIN_TEXT_CONTRAST
from gestalt.palettes import BACKGROUND_COLORS
from gestalt.theme import SPACING, active_background

LABEL_GAP = SPACING[0]
"""Space between a line's last point and its name, in px: the smallest step of the Spacing scale,
so the name groups with its own line (proximity: Kubovy, Holcombe & Wagemans, 1998, via
Wagemans et al., 2012; ADR 0004). No source measures a best distance (docs/research/layout.md)."""

_FACET_CHANNELS = ("row", "column", "facet")
_END, _LAST = "gestalt_end", "gestalt_last"


def label(chart: Any, field: str | None = None, at: Literal["end"] = "end") -> alt.LayerChart:
    """Return ``chart`` with each line named at its right end, and no legend for the names.

    Wilke, *Fundamentals of Data Visualization* (2019), ch. 20: a legend makes the reader look
    away and back; a name beside its line does not. Each name sits ``LABEL_GAP`` px right of its
    series' last point, vertically centred on it (the line-feature case of cartographic name
    placement; docs/research/layout.md section 7), and hangs outside the plot. It is drawn in its
    line's hue, made darker (on light) or lighter (on dark) until it reads as text: 4.5:1 against
    the background (ADR 0005).

    ``chart`` is one line chart. ``field`` is the field that splits it into series; by default the
    one on color, or with no color, the one on detail. The color legend for ``field`` is turned
    off; any other legend stays. Lines are named where Vega draws their last point, so aggregated
    and transformed values work. The result is an ordinary layer chart: layer, facet or
    concatenate it afterwards.
    """
    if at != "end":
        raise ValueError(f'label() takes at="end", not at={at!r}.')
    _require_lines(chart)
    encoding: dict[str, Any] = chart.to_dict().get("encoding", {})
    series = _series(encoding, field)
    title = series.get("title") or series["field"]

    lines = chart
    if encoding.get("color", {}).get("field") == series["field"]:
        lines = chart.encode(color=alt.Color.from_dict({**encoding["color"], "legend": None}))
    colors = _readable_colors(chart, title)
    names = _ends(chart, encoding, series["field"])
    names.mark = alt.MarkDef(type="text", align="left", baseline="middle", dx=LABEL_GAP)
    names.encoding = alt.FacetedEncoding.from_dict(
        {
            "x": encoding["x"],
            "y": encoding["y"],
            "text": {"field": series["field"], "type": series["type"], "title": title},
            "color": {
                "field": series["field"],
                "type": series["type"],
                "scale": {"domain": list(colors), "range": list(colors.values())},
                "legend": None,
            },
        }
    )
    labelled: alt.LayerChart = alt.layer(lines, names).resolve_scale(color="independent")
    return labelled


def _require_lines(chart: Any) -> None:
    """Refuse anything but one line chart whose lines run left to right."""
    compose = "label the line chart first, then layer, facet or concatenate the result."
    if not isinstance(chart, alt.Chart):
        raise ValueError(f"label() takes one line chart, not a {type(chart).__name__}: {compose}")
    encoding = chart.to_dict().get("encoding", {})
    faceted = [c for c in _FACET_CHANNELS if c in encoding]
    if faceted:
        raise ValueError(
            f"label() takes one line chart, not one faceted by {', '.join(faceted)}: {compose}"
        )
    mark = chart.mark if isinstance(chart.mark, str) else chart.mark.to_dict()["type"]
    rule = 'label(at="end") names lines at their right end'
    if mark != "line":
        raise ValueError(f"{rule}; this chart draws {mark} marks.")
    if "order" in encoding:
        raise ValueError(f"{rule}; this chart draws its lines in an order of its own.")


def _series(encoding: dict[str, Any], field: str | None) -> dict[str, Any]:
    """The encoding that splits the lines into series: ``field`` on color or detail, or else the
    field on color, or else the one field on detail."""
    detail = encoding.get("detail", [])
    candidates = [encoding["color"]] if "field" in encoding.get("color", {}) else []
    candidates += [d for d in (detail if isinstance(detail, list) else [detail]) if "field" in d]
    if field is not None:
        chosen = [c for c in candidates if c["field"] == field]
        if not chosen:
            fields = ", ".join(c["field"] for c in candidates) or "none"
            raise ValueError(
                f"label() names the series the lines are split by, on color or detail "
                f"({fields}); {field} is not one of them."
            )
        return dict(chosen[0])
    if "field" in encoding.get("color", {}) or len(candidates) == 1:
        return dict(candidates[0])
    fields = ", ".join(c["field"] for c in candidates)
    raise ValueError(
        f"label() cannot tell which field names the lines ({fields or 'none on color or detail'}): "
        "pass it as field=."
    )


def _ends(chart: alt.Chart, encoding: dict[str, Any], field: str) -> alt.Chart:
    """``chart`` cut down to each series' last point: the rows at its largest x that has a y.

    The rows are kept, not drawn, so the chart's own aggregates and time units then give the
    value Vega draws at the end of the line.
    """
    x, y = encoding["x"], encoding["y"]
    ends = chart
    if "field" in y:
        ends = ends.transform_filter(f"isValid(datum[{json.dumps(y['field'])}])")
    if "timeUnit" in x:
        ends = ends.transform_timeunit(as_=_END, field=x["field"], timeUnit=x["timeUnit"])
    elif "bin" in x:
        ends = ends.transform_bin(as_=_END, field=x["field"], bin=x["bin"])
    else:
        ends = ends.transform_calculate(**{_END: f"datum[{json.dumps(x['field'])}]"})
    ends = ends.transform_joinaggregate(
        [alt.JoinAggregateFieldDef(op="max", field=_END, **{"as": _LAST})], groupby=[field]
    )
    temporal = x.get("type") == "temporal" or "timeUnit" in x
    same = (
        f"time(datum.{_END}) === time(datum.{_LAST})"
        if temporal
        else f"datum.{_END} === datum.{_LAST}"
    )
    return ends.transform_filter(same)


def _readable_colors(chart: alt.Chart, title: str) -> dict[str, str]:
    """Each series' line color, as Vega draws it, shifted to read as text (ADR 0005)."""
    background = BACKGROUND_COLORS[active_background()]
    drawn = layout.line_colors(layout.scene(chart.to_dict()), title)
    return {name: readable(color, background) for name, color in drawn.items()}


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
