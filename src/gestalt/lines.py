"""The lines Form: change over time, each line named where it ends (Tufte, Few, Wilke)."""

import json
from collections.abc import Sequence
from typing import Any

import altair as alt
import pandas as pd

from gestalt.fields import (
    categories,
    field_type,
    require_columns,
    require_numbers,
    require_one_row_per,
)
from gestalt.form import fallen_back, finished, verified
from gestalt.label import LAST, with_end_labels
from gestalt.palettes import CONTEXT_GRAY, categorical
from gestalt.small_multiples import rows
from gestalt.theme import active_background

HEIGHT = 300
"""The plot's height in px; its width fills the container. gestalt's own choice: tall enough for
five End labels to clear each other with room to spare, short enough to sit beside text."""
CONTEXT_STROKE = 1.5
"""Line width of the context, in px. Few, *Now You See It* (2009): data that is not the Focus
recedes, so it is drawn thinner as well as gray; 1.5px against Altair's 2px is gestalt's own."""
FOCUS_STROKE = 2.5
"""Line width of the Focus, in px. Few, *Now You See It* (2009): emphasis by a heavier line as
well as a stronger color, so the Focus still stands out where color alone is not seen."""

SeriesValue = str | int | float | bool

_SMALL_MULTIPLES_INSTEAD = (
    "gestalt drew small multiples instead; pass small_multiples=True to ask for this."
)
"""What a ``FallbackWarning`` says ``lines()`` drew for more series than colors (ADR 0006)."""


def lines(
    data: pd.DataFrame,
    x: str,
    y: str,
    series: str | None = None,
    highlight: SeriesValue | Sequence[SeriesValue] | None = None,
    small_multiples: bool = False,
    title: str | None = None,
) -> alt.Chart | alt.LayerChart | alt.VConcatChart:
    """A line chart of ``y`` over ``x``, one line per value of ``series``, each named at its end.

    Field types come from the columns: dates are temporal, numbers quantitative, and anything else
    nominal, drawn along x in the order the data gives (or a categorical column's own order). Each
    row is one point: data with two rows for one ``x`` (and ``series``) is refused, so aggregate
    it first. Numeric axes span the data rather than zero: a line's message is its slope, which a
    zero baseline flattens; only bars, whose message is length, must start at zero (Few, *Show Me
    the Numbers*, 2nd ed., 2012).

    Each line is named at its right end, in place of a legend (Wilke, *Fundamentals of Data
    Visualization*, 2019, ch. 20), and the chart is checked at a phone's and a desktop's width.
    When the names cannot all be placed legibly, it is drawn with a legend instead, in the order
    the lines end (Huestegge & Philipp, "Effects of spatial compatibility on integration
    processes in graph comprehension", 2011), and a ``FallbackWarning`` says so (ADR 0006). The
    legend can only differ from the names, so it is drawn only when the names were the problem.

    Each series takes the next categorical color in the order the lines end, top to bottom, so a
    fallback legend lists the colors in palette order: gestalt's own choice. The reader could not
    tell apart more series than the palette has colors, so those are drawn as small multiples
    instead, with a ``FallbackWarning``: Tufte's small multiples (*Envisioning Information*, 1990),
    which tell series apart by place rather than color (ADR 0007). A Focus with more series than
    colors is refused.

    ``highlight`` names the series in Focus, one or several. Few, *Now You See It* (2009): draw
    the data that matters in a strong color and the rest in Context gray. Only the Focus takes
    colors (the Highlight first), so any number of series may be drawn as context; the Focus is
    also drawn heavier (``FOCUS_STROKE``) and on top of the context, in its own layer (ADR 0003).
    Every line keeps its name, the context's in a readable gray; in a fallback the legend names
    the Focus only, since gray lines cannot be told apart by a legend.

    ``small_multiples=True`` draws one compact row per series instead, on shared scales, in the
    order the lines end (``small_multiples.rows``; ADR 0007): what Tufte calls sparklines, drawn
    to be compared. Every line is gray but those in Focus. Without a series it draws one row.
    The chart carries the gestalt theme for the background ``use_theme()`` chose.
    """
    if series is None and highlight is not None:
        raise ValueError("lines() highlights one of the series: there is no series=; pass one.")
    require_columns("lines", data, [x, y] if series is None else [x, y, series])
    data = data.reset_index(drop=True)
    keys = [x] if series is None else [x, series]
    require_one_row_per("lines", data, keys)
    require_numbers("lines", data, [y])
    frame = data.assign(**{LAST: _last_points(data, x, y, keys[1:])})
    x_axis, y_axis = _position(alt.X, data[x]), _position(alt.Y, data[y])
    if series is None:
        order: list[Any] = [y]
    else:
        ends = frame[frame[LAST]].sort_values(y, ascending=False, kind="stable")
        order = list(ends[series])
        empty = [name for name in categories(data[series]) if name not in order]
        if empty:
            raise ValueError(
                f"lines() draws a line per series: {', '.join(map(str, empty))} has no values; "
                "drop it from the data."
            )
    focus = order if highlight is None else _highlighted(highlight, order, str(series))
    if small_multiples:
        focus = [] if highlight is None else focus
    refusal = _color_refusal(focus, highlighted=highlight is not None)
    if refusal is not None and highlight is not None:
        raise ValueError(refusal)
    if refusal is not None:
        gray = rows(frame, x_axis, y_axis, y, series, dict.fromkeys(order, CONTEXT_GRAY))
        return fallen_back(finished(gray, title), refusal, _SMALL_MULTIPLES_INSTEAD)
    colors = dict(zip(focus, _palette(), strict=False))
    line_colors = {name: colors.get(name, CONTEXT_GRAY) for name in order}
    if small_multiples:
        stacked = rows(frame, x_axis, y_axis, y, series, line_colors)
        return verified(
            finished(stacked, title), "lines() draws only small multiples that pass check()"
        )
    points: alt.Chart = (
        alt.Chart(frame)
        .mark_line()
        .encode(x=x_axis, y=y_axis)
        .properties(width="container", height=HEIGHT)
    )
    if series is None:
        return verified(finished(points, title), "lines() draws only lines that pass check()")
    chart, context = points, []
    if highlight is not None:
        in_focus = f"indexof({json.dumps(focus)}, datum[{json.dumps(series)}]) >= 0"
        gray = points.mark_line(strokeWidth=CONTEXT_STROKE).encode(
            color=alt.value(CONTEXT_GRAY), detail=alt.Detail(series, type="nominal")
        )
        context = [gray.transform_filter(f"!({in_focus})")]
        chart = points.mark_line(strokeWidth=FOCUS_STROKE).transform_filter(in_focus)
    color = alt.Color(
        series, type="nominal", scale=alt.Scale(domain=focus, range=list(colors.values()))
    )
    named = with_end_labels(
        [*context, chart.encode(color=color.legend(None))], points, series, line_colors
    )
    with_legend = chart.encode(color=color)
    return verified(
        finished(named, title),
        "lines() names each line at its end, but these names cannot all be placed legibly",
        fallback=finished(alt.layer(*context, with_legend) if context else with_legend, title),
        instead="gestalt drew a legend instead, in the order the lines end.",
    )


def _palette() -> tuple[str, ...]:
    """The categorical colors for the active background."""
    return categorical(active_background() == "dark").colors


def _color_refusal(colored: list[Any], highlighted: bool) -> str | None:
    """Why the series ``colored`` cannot each take a color of their own, or ``None`` if they can:
    the reader could not tell apart more than the palette has."""
    background = active_background()
    palette = categorical(background == "dark").colors
    if len(colored) <= len(palette):
        return None
    fix = "highlight fewer" if highlighted else "pass highlight= to focus on a few"
    return (
        f"lines() tells series apart by color: {len(colored)} series is more than the "
        f"{len(palette)} colors of the {background} palette; {fix}."
    )


def _highlighted(
    highlight: SeriesValue | Sequence[SeriesValue], order: list[Any], series: str
) -> list[Any]:
    """The series in Focus, in the order their lines end."""
    given: list[Any] = (
        list(highlight)
        if isinstance(highlight, Sequence) and not isinstance(highlight, str)
        else [highlight]
    )
    wanted = [v.item() if hasattr(v, "item") else v for v in given]  # numpy scalars, as Python
    if not wanted:
        raise ValueError("lines() highlights one or more series: the list is empty; name one.")
    for value in wanted:
        if value not in order:
            raise ValueError(
                f"lines() highlights series of {series!r}: {value!r} is not one of them; "
                f"pick from {', '.join(map(str, order))}."
            )
    return [name for name in order if name in wanted]


def _position(channel: type[alt.X] | type[alt.Y], column: pd.Series) -> Any:
    """The encoding of ``column`` on x or y, typed from its dtype."""
    name, kind = str(column.name), field_type(column)
    if kind == "quantitative":
        return channel(name, type=kind, scale=alt.Scale(zero=False))
    if kind == "nominal":
        return channel(name, type=kind, sort=categories(column))
    return channel(name, type=kind)


def _last_points(data: pd.DataFrame, x: str, y: str, series: list[str]) -> Any:
    """Which rows are their line's last point: the one with a y drawn farthest right."""
    at = data[x]
    if field_type(at) == "nominal":
        at = at.map({value: i for i, value in enumerate(categories(at))})
    drawn = at[data[y].notna()]
    if not series:
        return data.index == drawn.idxmax()
    farthest = drawn.groupby(data.loc[drawn.index, series[0]]).idxmax()
    return data.index.isin(farthest)
