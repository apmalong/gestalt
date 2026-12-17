"""Focus: draw chosen series in the highlight and the rest in context gray (Few; ADR 0003)."""

import json
from typing import Any

import altair as alt

from gestalt.palettes import CONTEXT_GRAY, highlight
from gestalt.theme import active_background

CONTEXT_STROKE = 1.5
"""Line width of the context, in px: thinner than Altair's 2px default so it recedes."""
FOCUS_STROKE = 2.5
"""Line width of the focus, in px. Few, *Now You See It* (2009): emphasis by a heavier line as
well as a stronger color, so the focus still stands out where color alone is not seen."""

SUPPORTED_MARKS = {"line"}
_FACET_CHANNELS = ("row", "column", "facet")


def focus(chart: Any, field: str, values: str | float) -> alt.LayerChart:
    """Return ``chart`` with the series where ``field`` equals ``values`` in focus.

    Few, *Now You See It* (2009): emphasize the data that matters with a strong color and a
    heavier line, and draw everything else in context gray. The result is two layers, the context
    first and the focus on top, because Vega draws the series of one line mark in sorted order
    whatever their color (ADR 0003). The chart's own color title and legend settings carry over to
    the focus layer.
    """
    _require_supported(chart)
    dark = active_background() == "dark"
    encoding = chart.to_dict().get("encoding", {})
    # A Vega expression: Altair's typed filters have no typed way to negate "one of".
    in_focus = f"indexof({json.dumps([values])}, datum[{json.dumps(field)}]) >= 0"

    context = _with_mark(chart, strokeWidth=CONTEXT_STROKE).encode(
        color=alt.value(CONTEXT_GRAY),
        detail=[*_as_list(encoding.get("detail")), alt.Detail(f"{field}:N")],
    )
    color = {
        **_own_color(encoding, field),
        "field": field,
        "type": "nominal",
        "scale": {"domain": [values], "range": [highlight(dark)]},
    }
    focused = _with_mark(chart, strokeWidth=FOCUS_STROKE).encode(color=alt.Color(**color))

    layered: alt.LayerChart = alt.layer(
        context.transform_filter(f"!({in_focus})"),
        focused.transform_filter(in_focus),
    )
    return layered


def _own_color(encoding: dict[str, Any], field: str) -> dict[str, Any]:
    """The chart's color settings (title, legend) when its color already encodes ``field``."""
    color = encoding.get("color", {})
    if color.get("field") != field:
        return {}
    return {k: v for k, v in color.items() if k not in ("scale", "condition")}


def _as_list(detail: Any) -> list[Any]:
    if detail is None:
        return []
    return list(detail) if isinstance(detail, list) else [detail]


def _require_supported(chart: Any) -> None:
    """Refuse a chart focus() cannot rebuild as layers: not one unlayered, unfaceted chart of a
    supported mark (ADR 0003)."""
    if not isinstance(chart, alt.Chart):
        raise ValueError(
            f"focus() needs one alt.Chart, not a {type(chart).__name__}: layer or facet the "
            "result instead."
        )
    encoding = chart.to_dict().get("encoding", {})
    faceted = [c for c in _FACET_CHANNELS if c in encoding]
    if faceted:
        raise ValueError(f"focus() cannot rebuild a chart faceted by {', '.join(faceted)}.")
    mark = _mark_definition(chart)["type"]
    if mark not in SUPPORTED_MARKS:
        raise ValueError(
            f"focus() supports {', '.join(sorted(SUPPORTED_MARKS))} marks, not {mark}."
        )


def _mark_definition(chart: alt.Chart) -> dict[str, Any]:
    mark = chart.mark
    return {"type": mark} if isinstance(mark, str) else dict(mark.to_dict())


def _with_mark(chart: alt.Chart, **properties: Any) -> alt.Chart:
    """A copy of ``chart`` with its mark's other properties kept and ``properties`` set."""
    copy: alt.Chart = chart.copy()
    copy.mark = alt.MarkDef(**{**_mark_definition(chart), **properties})
    return copy
