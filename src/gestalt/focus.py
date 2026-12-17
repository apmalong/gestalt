"""Focus: draw chosen series in the highlight and the rest in context gray (Few; ADR 0003)."""

import json
from collections.abc import Sequence
from typing import Any

import altair as alt

from gestalt.palettes import CONTEXT_GRAY, categorical
from gestalt.theme import active_background

CONTEXT_STROKE = 1.5
"""Line width of the context, in px: thinner than Altair's 2px default so it recedes."""
FOCUS_STROKE = 2.5
"""Line width of the focus, in px. Few, *Now You See It* (2009): emphasis by a heavier line as
well as a stronger color, so the focus still stands out where color alone is not seen."""

SUPPORTED_MARKS = {"line", "point", "bar"}
_FACET_CHANNELS = ("row", "column", "facet")
_STACK_BY_CHANNELS = ("color", "detail", "opacity", "size")


Value = str | float


def focus(chart: Any, field: str, values: Value | Sequence[Value]) -> alt.LayerChart:
    """Return ``chart`` with the series where ``field`` is one of ``values`` in focus.

    One value is drawn in the highlight; several take the categorical palette's colors in the
    order given (the highlight is its first color).

    Few, *Now You See It* (2009): emphasize the data that matters with a strong color and a
    heavier line, and draw everything else in context gray. The result is two layers, the context
    first and the focus on top, because Vega draws the series of one line mark in sorted order
    whatever their color (ADR 0003). The chart's own color title and legend settings carry over to
    the focus layer.
    """
    _require_supported(chart)
    dark = active_background() == "dark"
    chosen = [values] if isinstance(values, str | int | float) else list(values)
    colors = categorical(dark).colors
    if not chosen or len(chosen) > len(colors):
        raise ValueError(
            f"focus() takes 1 to {len(colors)} values, one per categorical color "
            f"({len(colors)} colors on this background); got {len(chosen)}."
        )
    encoding = chart.to_dict().get("encoding", {})
    # A Vega expression: Altair's typed filters have no typed way to negate "one of".
    in_focus = f"indexof({json.dumps(chosen)}, datum[{json.dumps(field)}]) >= 0"

    lines = _mark_definition(chart)["type"] == "line"
    context = _with_mark(chart, **({"strokeWidth": CONTEXT_STROKE} if lines else {})).encode(
        color=alt.value(CONTEXT_GRAY)
    )
    if lines:  # with its color now a constant, the context needs detail to keep lines apart
        context = context.encode(
            detail=[*_as_list(encoding.get("detail")), alt.Detail(f"{field}:N")]
        )
    color = {
        **_own_color(encoding, field),
        "field": field,
        "type": "nominal",
        "scale": {"domain": chosen, "range": list(colors[: len(chosen)])},
    }
    focused = _with_mark(chart, **({"strokeWidth": FOCUS_STROKE} if lines else {})).encode(
        color=alt.Color(**color)
    )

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
    if mark == "bar" and _stacked(encoding):
        raise ValueError(
            "focus() cannot gray part of a stacked bar: segments are read against each other. "
            "Unstack it (stack=None) or draw one bar per series."
        )


def _stacked(encoding: dict[str, Any]) -> bool:
    """Whether Vega-Lite stacks these bars: explicitly, or by default when a color, detail,
    opacity or size field splits bars that share a position."""
    positions = [encoding[c] for c in ("x", "y") if c in encoding]
    if any(p.get("stack") not in (None, False) for p in positions if "stack" in p):
        return True
    if any("stack" in p for p in positions):  # stack=None or False: explicitly unstacked
        return False
    placed = {encoding[c].get("field") for c in ("x", "y", "xOffset", "yOffset") if c in encoding}
    splits = [d.get("field") for c in _STACK_BY_CHANNELS for d in _as_list(encoding.get(c)) if d]
    return any(f is not None and f not in placed for f in splits)


def _mark_definition(chart: alt.Chart) -> dict[str, Any]:
    mark = chart.mark
    return {"type": mark} if isinstance(mark, str) else dict(mark.to_dict())


def _with_mark(chart: alt.Chart, **properties: Any) -> alt.Chart:
    """A copy of ``chart`` with its mark's other properties kept and ``properties`` set."""
    copy: alt.Chart = chart.copy()
    copy.mark = alt.MarkDef(**{**_mark_definition(chart), **properties})
    return copy
