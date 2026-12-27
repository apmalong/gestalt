"""The lines Form: change over time, each line named where it ends (Tufte, Few, Wilke)."""

import json
import warnings
from collections.abc import Sequence
from typing import Any

import altair as alt
import pandas as pd

from gestalt.fields import (
    Value,
    categories,
    dates_as_names,
    drawn_columns,
    field_type,
    highlighted,
    require_numbers,
    require_one_row_per,
    require_series,
    require_series_values,
)
from gestalt.form import (
    SMALL_MULTIPLES_INSTEAD,
    WIDTHS,
    BankingWarning,
    fallen_back,
    finished,
    too_many_colors,
    verified,
)
from gestalt.label import LAST, with_end_labels
from gestalt.layout import Line, banked_ratio, plot_size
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
BANKING_MARGIN = 2
"""How many times narrower than its banked ratio a plot is drawn before ``lines()`` warns that its
slopes read steeper than they are: gestalt's own margin, so a chart near its banking stays quiet.
Wider than banked never warns: Talbot, Gerth & Hanrahan found aspect ratios near or wider than
banking read best ("An Empirical Model of Slope Ratio Comparisons", 2012), and Tufte prefers
charts wider than tall (*The Visual Display of Quantitative Information*, 1983, p. 190)."""


def lines(
    data: pd.DataFrame,
    x: str,
    y: str,
    *,
    series: str | None = None,
    highlight: Value | Sequence[Value] | None = None,
    small_multiples: bool = False,
    title: str | None = None,
) -> alt.LayerChart | alt.VConcatChart:
    """A line chart of ``y`` over ``x``, one line per value of ``series``, each named at its end.

    Field types come from the columns: dates are temporal, numbers quantitative, and anything else
    nominal, drawn along x in the order the data gives (or a categorical column's own order). Each
    row is one point: data with two rows for one ``x`` (and ``series``) is refused, so aggregate
    it first. Numeric axes span the data rather than zero: a line's message is its slope, which a
    zero baseline flattens; only bars, whose message is length, must start at zero (Few, *Show Me
    the Numbers*, 2nd ed., 2012).

    Each line is named at its right end, in place of a legend (Wilke, *Fundamentals of Data
    Visualization*, 2019, ch. 20): the End label sits ``LABEL_GAP`` (4px) past the last point, in
    its line's hue at text contrast (ADR 0005). End labels of lines that end close together move
    apart, vertically only and in the order of their lines, by the least total distance. The
    chart is checked at a phone's and a desktop's width.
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
    The chart carries the gestalt theme for the background ``use_theme()`` chose. A chart of one
    view is a layer, so ``+`` adds a layer of your own to it; small multiples, a stack of rows,
    take none (ADR 0006).

    A series column holding missing values is refused, since a series is named by its value: a
    date by its day, and its time unless that is midnight.

    A chart drawn much taller than its data's arc-length banking, at a phone's width, raises a
    ``BankingWarning`` that gives the height that banks it (Talbot, Gerth & Hanrahan, 2011;
    ADR 0004): its slopes read steeper than they are. It is only a warning, and a chart drawn
    wider than banked never raises it. Small multiples are not banked.
    """
    data = drawn_columns("lines", data, [x, y] if series is None else [x, y, series])
    require_series("lines", series, highlight=highlight)
    require_series_values("lines", data, series)
    if series == x and field_type(data[x]) == "temporal" and not small_multiples:
        raise ValueError(
            f"lines() draws a line per series: {x!r} is both x and the series, so each line would "
            "be one point; pass another series."
        )
    data, highlight = dates_as_names(data, series, highlight, [x, y])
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
    focus = order if highlight is None else highlighted("lines", highlight, order, str(series))
    if small_multiples:
        focus = [] if highlight is None else focus
    refusal = too_many_colors("lines", focus, highlighted=highlight is not None)
    if refusal is not None and highlight is not None:
        raise ValueError(refusal)
    if refusal is not None:
        gray = rows(frame, x_axis, y_axis, y, series, dict.fromkeys(order, CONTEXT_GRAY))
        return fallen_back(finished(gray, title, "lines"), refusal, SMALL_MULTIPLES_INSTEAD)
    colors = dict(zip(focus, _palette(), strict=False))
    line_colors = {name: colors.get(name, CONTEXT_GRAY) for name in order}
    if small_multiples:
        stacked = rows(frame, x_axis, y_axis, y, series, line_colors)
        return verified(
            finished(stacked, title, "lines"),
            "lines() draws only small multiples that pass check()",
        )
    points: alt.Chart = (
        alt.Chart(frame)
        .mark_line()
        .encode(x=x_axis, y=y_axis)
        .properties(width="container", height=HEIGHT)
    )
    paths = _drawn_lines(data, x, y, series)
    if series is None:
        return _banked(
            verified(
                finished(alt.layer(points), title, "lines"),
                "lines() draws only lines that pass check()",
            ),
            paths,
        )
    chart, context = points, []
    if highlight is not None:
        under, chart = focus_layers(points, focus, series)
        context = [under]
    color = alt.Color(
        series, type="nominal", scale=alt.Scale(domain=focus, range=list(colors.values()))
    )
    named = with_end_labels(
        [*context, chart.encode(color=color.legend(None))], points, series, line_colors
    )
    with_legend = chart.encode(color=color)
    return _banked(
        verified(
            finished(named, title, "lines"),
            "lines() names each line at its end, but these names cannot all be placed legibly",
            fallback=finished(alt.layer(*context, with_legend), title, "lines"),
            instead="gestalt drew a legend instead, in the order the lines end.",
        ),
        paths,
    )


def _banked[C: alt.TopLevelMixin](chart: C, paths: list[Line]) -> C:
    """``chart``, with a ``BankingWarning`` if its plot, drawn at the narrowest of ``WIDTHS``, is
    under the banked ratio of ``paths`` by more than ``BANKING_MARGIN`` times
    (``layout.banked_ratio``: Talbot, Gerth & Hanrahan, 2011): drawn that much taller, its slopes
    read steeper than they are. It only warns: the chart is the one asked for (ADR 0004)."""
    banked = banked_ratio(paths)
    if banked is None:
        return chart
    width = min(WIDTHS)
    across, down = plot_size(chart.to_dict(), width)
    if across / down >= banked / BANKING_MARGIN:
        return chart
    warnings.warn(
        f"lines() draws this chart {across / down:.1f}:1 at {width}px, taller than the "
        f"{banked:.1f}:1 arc-length banking suggests (Talbot et al. 2011), so its slopes read "
        f"steeper; to draw it wider, lower its height: "
        f"`.properties(height={max(1, round(across / banked))})`.",
        BankingWarning,
        stacklevel=3,
    )
    return chart


def focus_layers(drawn: alt.Chart, focus: list[Any], series: str) -> tuple[alt.Chart, alt.Chart]:
    """The lines of ``drawn`` split in two layers, to draw in this order: the series outside
    ``focus`` in Context gray, ``CONTEXT_STROKE`` wide, and the series in it ``FOCUS_STROKE``
    wide, for the caller to color. Layers, not one conditional color, so a line in Focus never
    passes under a gray one (Few, *Now You See It*, 2009; ADR 0003)."""
    in_focus = f"indexof({json.dumps(focus)}, datum[{json.dumps(series)}]) >= 0"
    context = (
        drawn.mark_line(strokeWidth=CONTEXT_STROKE)
        .encode(color=alt.value(CONTEXT_GRAY), detail=alt.Detail(series, type="nominal"))
        .transform_filter(f"!({in_focus})")
    )
    return context, drawn.mark_line(strokeWidth=FOCUS_STROKE).transform_filter(in_focus)


def _palette() -> tuple[str, ...]:
    """The categorical colors for the active background."""
    return categorical(active_background() == "dark").colors


def _position(channel: type[alt.X] | type[alt.Y], column: pd.Series) -> Any:
    """The encoding of ``column`` on x or y, typed from its dtype."""
    name, kind = str(column.name), field_type(column)
    if kind == "quantitative":
        return channel(name, type=kind, scale=alt.Scale(zero=False))
    if kind == "nominal":
        return channel(name, type=kind, sort=categories(column))
    return channel(name, type=kind)


def _drawn_lines(data: pd.DataFrame, x: str, y: str, series: str | None) -> list[Line]:
    """Each line as its points, left to right, in numbers: x as ``_across`` places it."""
    points = pd.DataFrame({"x": _across(data[x]), "y": data[y]}).dropna()
    groups = [points] if series is None else [g for _, g in points.groupby(data[series])]
    return [list(zip(g["x"], g["y"], strict=True)) for g in (g.sort_values("x") for g in groups)]


def _across(column: pd.Series) -> pd.Series:
    """Where each value of the x column is drawn, as a number: a category at its place in
    order, a date in seconds from the first, a number as itself."""
    kind = field_type(column)
    if kind == "nominal":
        return column.map({value: i for i, value in enumerate(categories(column))})
    if kind == "temporal":
        seconds: pd.Series = (column - column.min()).dt.total_seconds()
        return seconds
    return column


def _last_points(data: pd.DataFrame, x: str, y: str, series: list[str]) -> Any:
    """Which rows are their line's last point: the one with a y drawn farthest right."""
    at = _across(data[x])
    drawn = at[data[y].notna()]
    if not series:
        return data.index == drawn.idxmax()
    farthest = drawn.groupby(data.loc[drawn.index, series[0]]).idxmax()
    return data.index.isin(farthest)
