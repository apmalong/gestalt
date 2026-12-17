"""Focus: draw chosen series in the categorical colors and the rest in context gray (Few; ADR 0003).

One focus value takes the highlight, the first categorical color. On line marks the context is also
drawn thinner and the focus thicker; points and bars keep their size.
"""

import json
from collections.abc import Sequence
from typing import Any, Literal

import altair as alt
import vl_convert as vlc

from gestalt.palettes import CONTEXT_GRAY, categorical
from gestalt.theme import active_background

CONTEXT_STROKE = 1.5
"""Line width of the context, in px: thinner than Altair's 2px default so it recedes."""
FOCUS_STROKE = 2.5
"""Line width of the focus, in px. Few, *Now You See It* (2009): emphasis by a heavier line as
well as a stronger color, so the focus still stands out where color alone is not seen. Only
lines change width: a point's or bar's size encodes data or is read as area, so it is kept."""

SUPPORTED_MARKS = {"line", "point", "bar"}
_FACET_CHANNELS = ("row", "column", "facet")
_OFFSET_CHANNELS = ("xOffset", "yOffset")

FocusValue = str | int | float | bool


def focus(
    chart: Any,
    field: str,
    values: FocusValue | Sequence[FocusValue] | None = None,
    on: Literal["hover"] | None = None,
) -> alt.LayerChart:
    """Return ``chart`` with the series where ``field`` is one of ``values`` in focus.

    One value is drawn in the highlight; several take the categorical palette's colors in the
    order given (the highlight is its first color).

    Few, *Now You See It* (2009): emphasize the data that matters with a strong color, and draw
    everything else in context gray. Lines also get a heavier focus stroke (``FOCUS_STROKE``).
    The result is layered, the context first and the focus on top, because Vega draws the
    series of one line mark in sorted order whatever their color (ADR 0003). The chart's own
    color title and legend settings carry over to the focus layer.

    ``on="hover"`` makes the focus follow the pointer. Shneiderman, "The Eyes Have It" (1996):
    details on demand, so the reader picks the series to read. The series under the pointer, or
    the nearest line, is drawn on top in the highlight and every other series in gray. Before any
    pointer, and again after a mouse leaves, the chart shows its starting view: ``values`` in
    focus, or with no ``values`` every series in its own categorical color. A tap acts as a hover
    and stays until another series is tapped.
    """
    if on not in (None, "hover"):
        raise ValueError(f'focus() takes on=None or on="hover", not on={on!r}.')
    if on is None and values is None:
        raise ValueError('focus() needs values to focus, unless on="hover".')
    _require_supported(chart)
    colors = categorical(active_background() == "dark").colors
    chosen = None if values is None else _focus_values(values)
    if chosen is not None and not 1 <= len(chosen) <= len(colors):
        raise ValueError(
            f"focus() takes 1 to {len(colors)} values, one per categorical color "
            f"({len(colors)} colors on this background); got {len(chosen)}."
        )
    encoding = chart.to_dict().get("encoding", {})
    is_line = _mark_definition(chart)["type"] == "line"

    context = _with_stroke(chart, CONTEXT_STROKE, is_line).encode(color=alt.value(CONTEXT_GRAY))
    if is_line:  # with its color now a constant, the context needs detail to keep lines apart
        context = context.encode(
            detail=[*_as_list(encoding.get("detail")), alt.Detail(f"{field}:N")]
        )
    color = {**_own_color(encoding, field), "field": field, "type": "nominal"}
    if chosen is not None:
        color["scale"] = {"domain": chosen, "range": list(colors[: len(chosen)])}
    heavy = _with_stroke(chart, FOCUS_STROKE, is_line)
    focused = heavy.encode(color=alt.Color(**color))
    if chosen is not None:
        # A Vega expression: Altair's typed filters have no typed way to negate "one of".
        in_focus = f"indexof({json.dumps(chosen)}, datum[{json.dumps(field)}]) >= 0"
        focused = focused.transform_filter(in_focus)
        if on is None:
            context = context.transform_filter(f"!({in_focus})")

    if on is None:
        static: alt.LayerChart = alt.layer(context, focused)
        return static
    return _with_hover(chart, heavy, context, focused, color, is_line, colors[0])


def _with_hover(
    chart: alt.Chart,
    heavy: alt.Chart,
    context: alt.Chart,
    starting: alt.Chart,
    color: dict[str, Any],
    is_line: bool,
    highlight: str,
) -> alt.LayerChart:
    """Layer the hovered series (``heavy``, the chart with its focus stroke) over the starting
    view. The starting view and its legend hide while a series is hovered, so the hovered one
    stands alone against the gray context and no legend names colors that are not shown."""
    # A touch pointer fires pointerout as the finger lifts, which would undo the tap at once.
    hover = alt.selection_point(
        fields=[color["field"]],
        on="pointerover",
        clear="pointerout[event.pointerType !== 'touch']",
        nearest=is_line,
    )
    hovering = f"length(data({json.dumps(hover.name + '_store')}))"
    # Hidden by opacity, not filtered out: a filter would remove the mark under the pointer.
    fade = {"expr": f"{hovering} ? 0 : 1"}
    legend = color.get("legend", {})
    if legend is not None:
        color = {
            **color,
            "legend": {**legend, "symbolOpacity": fade, "labelOpacity": fade, "titleOpacity": fade},
        }
    starting = starting.encode(
        color=alt.Color(**color), opacity=alt.condition(hovering, alt.value(0), alt.value(1))
    )
    hovered = heavy.encode(color=alt.value(highlight)).transform_filter(
        {"param": hover.name, "empty": False}
    )
    if not is_line:
        layered: alt.LayerChart = alt.layer(context.add_params(hover), starting, hovered)
        return layered
    # Vega-Lite finds the nearest item only among point-like marks, not lines: an invisible
    # point layer on top carries the selection.
    targets = chart.mark_point(opacity=0).encode(color=alt.value(CONTEXT_GRAY)).add_params(hover)
    lines: alt.LayerChart = alt.layer(context, starting, hovered, targets)
    return lines


def _focus_values(values: Any) -> list[Any]:
    """``values`` as a list of plain Python scalars; numpy scalars become their Python value."""
    many = isinstance(values, Sequence) and not isinstance(values, str)
    chosen = [v.item() if hasattr(v, "item") else v for v in (values if many else [values])]
    if len(set(chosen)) != len(chosen):
        raise ValueError(f"focus() values must be distinct; got {chosen}.")
    return chosen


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
    supported mark, or bars that Vega-Lite stacks (ADR 0003)."""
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
    if mark == "bar" and _stacked(chart):
        raise ValueError(
            "focus() cannot gray part of a stacked bar. Cleveland & McGill (1984): a segment "
            "off the baseline sits on a non-aligned scale, so it cannot be read on its own. "
            "Draw one bar per series: aggregate the rows that share a bar, or pass stack=None "
            "on the quantitative axis."
        )


def _stacked(chart: alt.Chart) -> bool:
    """Whether Vega-Lite stacks these bars, asked of Vega-Lite itself: the compiled Vega spec has
    a stack transform. Grouped bars (an x or y offset) also compile to one, grouped by the offset
    field, but nothing stacks unless another field splits the groups into segments."""
    vega = vlc.vegalite_to_vega(chart.to_dict())
    stacks = [
        t for d in vega.get("data", []) for t in d.get("transform", []) if t["type"] == "stack"
    ]
    encoding = chart.to_dict().get("encoding", {})
    if any(c in encoding for c in _OFFSET_CHANNELS):
        return any(t.get("sort", {}).get("field") for t in stacks)
    return bool(stacks)


def _mark_definition(chart: alt.Chart) -> dict[str, Any]:
    mark = chart.mark
    return {"type": mark} if isinstance(mark, str) else dict(mark.to_dict())


def _with_stroke(chart: alt.Chart, width: float, is_line: bool) -> alt.Chart:
    """A copy of ``chart`` with its mark's properties kept, and ``width`` set if it is a line."""
    copy: alt.Chart = chart.copy()
    copy.mark = alt.MarkDef(
        **{**_mark_definition(chart), **({"strokeWidth": width} if is_line else {})}
    )
    return copy
