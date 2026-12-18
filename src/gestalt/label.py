"""Direct labels: name each line where it ends, in place of a legend (Wilke, ch. 20; ADR 0005)."""

import json
from typing import Any, Literal, NamedTuple

import altair as alt
from coloraide import Color

from gestalt import layout
from gestalt.check import MIN_TEXT_CONTRAST
from gestalt.theme import SPACING

LABEL_GAP = SPACING[0]
"""Space between a line's last point and its name, in px: the smallest step of the Spacing scale,
so the name groups with its own line (proximity: Kubovy, Holcombe & Wagemans, 1998, via
Wagemans et al., 2012; ADR 0004). No source measures a best distance (docs/research/layout.md)."""

_FACET_CHANNELS = ("row", "column", "facet")
_END, _LAST = "gestalt_end", "gestalt_last"
_COMPOSE = "label the line chart first, then layer, facet or concatenate the result."
_AT_END = 'label(at="end") names lines at their right end'


class Series(NamedTuple):
    """The field that splits a line chart into series, as the chart encodes it."""

    field: str
    type: str
    title: str


def label(chart: Any, field: str | None = None, at: Literal["end"] = "end") -> alt.LayerChart:
    """Return ``chart`` with each line named at its right end, and no legend for the names.

    Wilke, *Fundamentals of Data Visualization* (2019), ch. 20: a legend makes the reader look
    away and back; a name beside its line does not. Each name sits ``LABEL_GAP`` px right of its
    series' last point, vertically centred on it (the line-feature case of cartographic name
    placement; docs/research/layout.md section 7), and hangs outside the plot. Names that would
    collide move apart, vertically and in the order of their lines, by the least total distance
    (``_end_label_moves``); a chart whose height is ``"container"`` cannot be measured at its real
    height, so its names stay where they are. Each is drawn in its
    line's hue, made darker (on light) or lighter (on dark) until it reads as text: 4.5:1 against
    the background (ADR 0005).

    ``chart`` is a line chart, or a layer of line charts such as ``focus()`` returns: there each
    name takes its own line's color, the focus in the highlight's hue and the context in a
    readable gray. A chart whose colors change with a selection (``focus(on="hover")``) is
    refused, since a name's color is fixed when ``label()`` runs. ``field`` is the field that
    splits the lines into series; by default the one on color, or with no color, the one on
    detail. The color legend for ``field`` is turned off; any other legend stays. Lines are
    named where Vega draws their last point, in the x order the chart sorts by, so aggregated and
    transformed values work. The result is an ordinary layer chart: layer, facet or concatenate
    it afterwards.
    """
    if at != "end":
        raise ValueError(f'label() takes at="end", not at={at!r}.')
    layers = _line_layers(chart)
    whole: dict[str, Any] = chart.to_dict()
    encodings = [_require_lines(layer.to_dict(), layered=len(layers) > 1) for layer in layers]
    series = [_series(encoding, field) for encoding in encodings]
    colors = _readable_colors(whole, {s.title for s in series})

    lines, end_labels = [], []
    for layer, encoding, one in zip(layers, encodings, series, strict=True):
        drawn = _without_background(layer)
        if encoding.get("color", {}).get("field") == one.field:
            drawn = drawn.encode(color=alt.Color.from_dict({**encoding["color"], "legend": None}))
        lines.append(drawn)
        end_labels.append(_end_labels(_without_background(layer), encoding, one, colors))
    if whole.get("height") != "container":
        moves = _end_label_moves(_layered(chart, lines + end_labels).to_dict(), series)
        if any(moves.values()):
            for names, one in zip(end_labels, series, strict=True):
                # A Vega expression, evaluated for each name: its move in px, by its series.
                names.mark.dy = alt.ExprRef(
                    f"({json.dumps(moves)})[datum[{json.dumps(one.field)}]] || 0"
                )
    return _layered(chart, lines + end_labels)


def _line_layers(chart: Any) -> list[alt.Chart]:
    """The line charts ``chart`` draws: itself, or each layer of a layer chart; otherwise a
    ``ValueError`` saying why ``label()`` cannot name its lines."""
    if _selects(chart):
        raise ValueError(
            "label() draws each name in its line's color, so the colors must be fixed; this "
            "chart changes them with a selection."
        )
    if isinstance(chart, alt.Chart):
        return [chart]
    if isinstance(chart, alt.LayerChart) and all(isinstance(c, alt.Chart) for c in chart.layer):
        return list(chart.layer)
    raise ValueError(f"label() takes a line chart, not a {type(chart).__name__}: {_COMPOSE}")


def _selects(chart: Any) -> bool:
    """Whether the chart, or any layer of it, has a selection or a color that depends on one."""
    spec = chart.to_dict() if isinstance(chart, alt.TopLevelMixin) else {}
    views = [spec, *spec.get("layer", [])]
    return any(
        "params" in v
        and any("select" in p for p in v["params"])
        or "condition" in v.get("encoding", {}).get("color", {})
        for v in views
    )


def _layered(chart: Any, layers: list[alt.Chart]) -> alt.LayerChart:
    """``layers`` as one chart: in place of a layer chart's own layers, keeping its data and
    settings, or around a single chart, taking over its background."""
    if isinstance(chart, alt.LayerChart):
        result: alt.LayerChart = chart.copy()
        result.layer = list[Any](layers)
    else:
        result = alt.layer(*layers)
        if chart.background is not alt.Undefined:
            result = result.properties(background=chart.background)
    resolved: alt.LayerChart = result.resolve_scale(color="independent")
    return resolved


def _end_labels(
    chart: alt.Chart, encoding: dict[str, Any], series: "Series", colors: dict[str, str]
) -> alt.Chart:
    """A text layer naming each of ``chart``'s lines beside its last point, in ``colors``."""
    end_labels = _last_points(chart, encoding, series.field)
    end_labels.mark = alt.MarkDef(type="text", align="left", baseline="middle", dx=LABEL_GAP)
    end_labels.encoding = alt.FacetedEncoding.from_dict(
        {
            "x": encoding["x"],
            "y": encoding["y"],
            "text": {"field": series.field, "type": series.type, "title": series.title},
            "color": {
                "field": series.field,
                "type": series.type,
                "scale": {"domain": list(colors), "range": list(colors.values())},
                "legend": None,
            },
        }
    )
    return end_labels


def _require_lines(spec: dict[str, Any], layered: bool) -> dict[str, Any]:
    """The encoding of one line chart whose lines run left to right; otherwise a ``ValueError``
    saying why not. A layer that is not lines makes the whole chart a composition."""
    encoding: dict[str, Any] = spec.get("encoding", {})
    faceted = [c for c in _FACET_CHANNELS if c in encoding]
    if faceted:
        raise ValueError(
            f"label() takes a line chart, not one faceted by {', '.join(faceted)}: {_COMPOSE}"
        )
    mark = spec["mark"] if isinstance(spec["mark"], str) else spec["mark"]["type"]
    if mark != "line":
        if layered:
            raise ValueError(f"label() takes layers of lines, not of {mark} marks: {_COMPOSE}")
        raise ValueError(f"{_AT_END}; this chart draws {mark} marks.")
    if "order" in encoding:
        raise ValueError(f"{_AT_END}; this chart draws its lines in an order of its own.")
    sort = encoding.get("x", {}).get("sort")
    if not (sort is None or isinstance(sort, list) or sort in ("ascending", "descending")):
        raise ValueError(f"{_AT_END}; this chart sorts x by {json.dumps(sort)}.")
    return encoding


def _series(encoding: dict[str, Any], field: str | None) -> Series:
    """The encoding that splits the lines into series: ``field`` on color or detail, or else the
    field on color, or else the one field on detail."""
    color = encoding.get("color", {})
    detail = encoding.get("detail", [])
    candidates = [color] if "field" in color else []
    candidates += [d for d in (detail if isinstance(detail, list) else [detail]) if "field" in d]
    fields = ", ".join(c["field"] for c in candidates)
    if field is not None:
        chosen = [c for c in candidates if c["field"] == field]
        if not chosen:
            raise ValueError(
                "label() names the series the lines are split by, on color or detail "
                f"({fields or 'none'}); {field} is not one of them."
            )
    elif "field" in color or len(candidates) == 1:
        chosen = candidates
    else:
        raise ValueError(
            f"label() cannot tell which field names the lines "
            f"({fields or 'none on color or detail'}): pass it as field=."
        )
    found = chosen[0]
    return Series(found["field"], found["type"], found.get("title") or found["field"])


def _without_background(chart: alt.Chart) -> alt.Chart:
    """A copy of ``chart`` without its own background, which only a layer's top level may set."""
    copy: alt.Chart = chart.copy()
    copy.background = alt.Undefined
    return copy


def _last_points(chart: alt.Chart, encoding: dict[str, Any], field: str) -> alt.Chart:
    """``chart`` cut down to each series' last point: the rows at the x drawn farthest right
    that have a y.

    The x order is the chart's own: its sort list, ascending or descending, and a reversed scale.
    The rows are kept, not drawn, so the chart's own aggregates and time units then give the
    value Vega draws at the end of the line.
    """
    x, y = encoding["x"], encoding["y"]
    sort = x.get("sort")
    leftward = (sort == "descending") != bool(x.get("scale", {}).get("reverse", False))
    ends = chart
    if "field" in y:
        ends = ends.transform_filter(f"isValid(datum[{json.dumps(y['field'])}])")
    value = f"datum[{json.dumps(x['field'])}]"
    if isinstance(sort, list):
        ends = ends.transform_calculate(**{_END: f"indexof({json.dumps(sort)}, {value})"})
    elif "timeUnit" in x:
        ends = ends.transform_timeunit(as_=_END, field=x["field"], timeUnit=x["timeUnit"])
    elif "bin" in x:
        ends = ends.transform_bin(as_=_END, field=x["field"], bin=x["bin"])
    else:
        ends = ends.transform_calculate(**{_END: value})
    farthest = alt.JoinAggregateFieldDef(
        op="min" if leftward else "max", field=_END, **{"as": _LAST}
    )
    ends = ends.transform_joinaggregate([farthest], groupby=[field])
    temporal = not isinstance(sort, list) and (x.get("type") == "temporal" or "timeUnit" in x)
    at_last = (
        f"time(datum.{_END}) === time(datum.{_LAST})"
        if temporal
        else f"datum.{_END} === datum.{_LAST}"
    )
    return ends.transform_filter(at_last)


def _end_label_moves(spec: dict[str, Any], series: list["Series"]) -> dict[str, float]:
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
    titles = {one.title for one in series}
    end_labels = sorted(
        (n for n in layout.labels(root) if titles & n.fields.keys()),
        key=lambda n: (n.box.middle, n.text),
    )
    plot = layout.plot_area(root)
    centers = [n.box.middle for n in end_labels]
    heights = [n.box.height for n in end_labels]
    placed = layout.spread(centers, heights, LABEL_GAP, plot.y1, plot.y2)
    return {
        next(n.fields[t] for t in titles if t in n.fields): round(new - old, 1)
        for n, old, new in zip(end_labels, centers, placed, strict=True)
    }


def _readable_colors(spec: dict[str, Any], titles: set[str]) -> dict[str, str]:
    """Each series' line color, as Vega draws it, shifted to read as text on the chart's
    background (ADR 0005)."""
    background = layout.background(spec)
    root = layout.scene(spec)
    drawn = {name: c for title in titles for name, c in layout.line_colors(root, title).items()}
    return {name: _readable(color, background) for name, color in drawn.items()}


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
