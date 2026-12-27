"""What the Forms that tell series apart by color share.

That is the Focus, each series' color, and what they draw when there are more series than colors.
"""

import json
from collections.abc import Callable
from typing import Any

import altair as alt
import pandas as pd

from gestalt.fields import FormName, categories, field_type
from gestalt.form import (
    SMALL_MULTIPLES_INSTEAD,
    checked,
    fallen_back,
    finished,
    require_colors,
    too_many_colors,
)
from gestalt.palettes import CONTEXT_GRAY
from gestalt.theme import active_look

FOCUS = "gestalt_focus"
"""The data column that marks each row in Focus."""
CONTEXT_STROKE = 1.5
"""Line width of the context, in px. Few, *Now You See It* (2009): data that is not the Focus
recedes, so it is drawn thinner as well as gray; 1.5px against Altair's 2px is gestalt's own."""
FOCUS_STROKE = 2.5
"""Line width of the Focus, in px. Few, *Now You See It* (2009): emphasis by a heavier line as
well as a stronger color, so the Focus still stands out where color alone is not seen."""


def in_focus(
    data: pd.DataFrame, field: str, focus: list[Any] | None
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """``data`` with its rows in Focus drawn last, and the color encoding that shows them.

    The rows whose ``field`` is in ``focus`` are marked, and sit on top. The encoding draws them in
    the Highlight and the rest in Context gray: Few, *Now You See It* (2009). Without a Focus, the
    data as given and no encoding.
    """
    if focus is None:
        return data, {}
    marked = data.assign(**{FOCUS: data[field].isin(focus)}).sort_values(FOCUS, kind="stable")
    return marked, {"color": focus_color(marked, field, focus)}


def focus_color(data: pd.DataFrame, field: str, focus: list[Any]) -> Any:
    """The color encoding that draws ``focus`` in the Highlight and the rest in Context gray.

    This is how Few, *Now You See It* (2009), sets apart the data that matters. ``data`` marks the
    rows in Focus in its ``FOCUS`` column. Each value's color is named on a scale of ``field``, so a
    Dashboard can find it and keep it one color across its parts (ADR 0013); dates, which a scale of
    names cannot match, are drawn by the ``FOCUS`` mark instead.
    """
    strong = active_look().highlight
    if field_type(data[field]) == "temporal":
        return alt.condition(f"datum.{FOCUS}", alt.value(strong), alt.value(CONTEXT_GRAY))
    values = [v.item() if hasattr(v, "item") else v for v in categories(data[field])]
    return alt.Color(
        field,
        type="nominal",
        scale=alt.Scale(
            domain=values, range=[strong if v in focus else CONTEXT_GRAY for v in values]
        ),
        legend=None,
        title=None,
    )


def told_apart(
    form: FormName,
    series: str,
    order: list[Any],
    focus: list[Any] | None,
    title: str | None,
    kind: str,
    together: Callable[[dict[str, Any]], alt.LayerChart],
    apart: Callable[[], alt.VConcatChart],
) -> alt.LayerChart | alt.VConcatChart:
    """The values of ``series`` told apart by color in one view, a chart of ``kind``.

    ``together`` draws it, given the color encoding, whose legend follows ``order``. More series
    than the palette has colors are drawn ``apart``, as small multiples, with a ``FallbackWarning``
    (ADR 0006, 0007).
    """
    if focus is not None:
        require_colors(form, focus)
        colored = [name for name in order if name in focus]
    else:
        colored = order
        refusal = too_many_colors(form, order)
        if refusal is not None:
            return fallen_back(finished(apart(), title, form), refusal, SMALL_MULTIPLES_INSTEAD)
    color = series_color(series, order, colored)
    return checked(form, together({"color": color}), title, kind)


def series_color(field: str, order: list[Any], colored: list[Any]) -> alt.Color:
    """The color of each series of ``field``.

    Those in ``colored`` take the categorical colors in turn, the rest of ``order`` Context gray,
    and a legend above the plot names the colored ones in that order, so legend and marks read alike
    (Huestegge & Philipp, 2011).
    """
    look = active_look()
    palette = dict(zip(colored, look.colors, strict=False))
    legend = alt.Legend(
        orient="top",
        direction="horizontal",
        title=None,
        values=colored,
        labelColor=look.ink,
    )
    return alt.Color(
        field,
        type="nominal",
        scale=alt.Scale(domain=order, range=[palette.get(s, CONTEXT_GRAY) for s in order]),
        legend=legend,
    )


def focus_layers(drawn: alt.Chart, focus: list[Any], series: str) -> tuple[alt.Chart, alt.Chart]:
    """The lines of ``drawn`` split in two layers, to draw in this order.

    First come the series outside ``focus`` in Context gray, ``CONTEXT_STROKE`` wide, and the series
    in it ``FOCUS_STROKE`` wide, for the caller to color. Layers, not one conditional color, so a
    line in Focus never passes under a gray one (Few, *Now You See It*, 2009; ADR 0003).
    """
    in_focus = f"indexof({json.dumps(focus)}, datum[{json.dumps(series)}]) >= 0"
    context = (
        drawn.mark_line(strokeWidth=CONTEXT_STROKE)
        .encode(color=alt.value(CONTEXT_GRAY), detail=alt.Detail(series, type="nominal"))
        .transform_filter(f"!({in_focus})")
    )
    return context, drawn.mark_line(strokeWidth=FOCUS_STROKE).transform_filter(in_focus)
