"""Focus: draw chosen series in the highlight and the rest in context gray (Few; ADR 0003)."""

import json
from typing import Any

import altair as alt

from gestalt.palettes import CONTEXT_GRAY, highlight
from gestalt.theme import active_background

CONTEXT_STROKE = 1.5  # px; context lines recede by weight as well as color (Few)
FOCUS_STROKE = 2.5  # px

SUPPORTED_MARKS = {"line"}
_FACET_CHANNELS = ("row", "column", "facet")


def focus(chart: Any, field: str, values: str) -> alt.LayerChart:
    """Return ``chart`` with the series where ``field`` equals ``values`` in focus.

    Few, *Now You See It* (2009): emphasize the data that matters with a strong color and a
    heavier line, and draw everything else in context gray. The result is two layers, the context
    first and the focus on top, because Vega draws the series of one line mark in sorted order
    whatever their color (ADR 0003).
    """
    _require_supported(chart)
    dark = active_background() == "dark"
    # A Vega expression, because Altair's typed filters cannot say "not one of".
    in_focus = f"indexof({json.dumps([values])}, datum[{json.dumps(field)}]) >= 0"
    context = _with_mark(chart, strokeWidth=CONTEXT_STROKE).encode(
        color=alt.value(CONTEXT_GRAY), detail=alt.Detail(f"{field}:N")
    )
    top = _with_mark(chart, strokeWidth=FOCUS_STROKE).encode(
        color=alt.Color(f"{field}:N", scale=alt.Scale(domain=[values], range=[highlight(dark)]))
    )
    layered: alt.LayerChart = alt.layer(
        context.transform_filter(f"!({in_focus})"),
        top.transform_filter(in_focus),
    )
    return layered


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
    mark = _mark_type(chart)
    if mark not in SUPPORTED_MARKS:
        raise ValueError(
            f"focus() supports {', '.join(sorted(SUPPORTED_MARKS))} marks, not {mark}."
        )


def _mark_type(chart: alt.Chart) -> str:
    mark = chart.mark
    return str(mark if isinstance(mark, str) else mark.type)


def _with_mark(chart: alt.Chart, **properties: Any) -> alt.Chart:
    """A copy of ``chart`` with its mark's other properties kept and ``properties`` set."""
    mark = chart.mark
    definition = {"type": mark} if isinstance(mark, str) else mark.to_dict()
    copy: alt.Chart = chart.copy()
    copy.mark = alt.MarkDef(**{**definition, **properties})
    return copy
