"""The dots Form: Cleveland's dot plot, one dot per name (or per name and series) on one scale."""

from collections.abc import Sequence
from typing import Any

import altair as alt
import pandas as pd

from gestalt.errors import GestaltError
from gestalt.fields import (
    Value,
    by_median,
    categories,
    field_type,
    is_ordered,
    read_table,
    require_numbers,
    require_one_row_per,
)
from gestalt.form import checked
from gestalt.palettes import CONTEXT_GRAY
from gestalt.series import in_focus, told_apart
from gestalt.small_multiples import titled
from gestalt.theme import GRID_OPACITY, SPACING, active_look

DOT_SIZE = SPACING[1] ** 2
"""Area of a dot, in px²: 8px across, so a dot reads as a mark rather than a speck. Cleveland,
*The Elements of Graphing Data* (1985), draws filled dots large enough to stand out from the
guide lines behind them; the size is gestalt's own."""
ROW_STEP = SPACING[2] + SPACING[1]
"""Height of each name's row, in px: as tall as a bar's band (``bars``), so dots and bars of the
same names line up."""


def dots(
    data: pd.DataFrame,
    x: str,
    y: str,
    *,
    series: str | None = None,
    highlight: Value | Sequence[Value] | None = None,
    small_multiples: bool = False,
    title: str | None = None,
) -> alt.LayerChart | alt.VConcatChart:
    """A dot plot of ``x`` for each name in ``y``, for comparing values by position.

    This is Cleveland's dot plot (Cleveland, *The Elements of Graphing Data*, 1985), position along
    one common scale, the most accurate judgement a reader makes (Cleveland & McGill, "Graphical
    perception", 1984).

    Names run down the y axis, each with a light dotted guide line to its dots (Cleveland,
    1985), and the x axis spans the data rather than zero: a dot's message is its position, not
    a length from a baseline. Dates are refused, since a dot plot over time is a line chart
    without its line, and names on x are refused with "swap x and y" (ADR 0008). Rows sort by
    value, largest first, or with a ``series`` by their median across it (Cleveland,
    *Visualizing Data*, 1993); an ordered category keeps its own order. ``data`` has one row per
    name (and series): aggregate first.

    With a ``series``, each name's row carries one dot per series, each series in its
    categorical color, named by a legend above the plot in the order the dots sit on the first
    row, left to right, so legend and dots read alike (Huestegge & Philipp, 2011). More series
    than the palette has colors are drawn as small multiples instead, with a ``FallbackWarning``
    (ADR 0006, 0007); ``small_multiples=True`` asks for them: one titled panel per series,
    stacked on shared scales.

    Without a series every dot takes the Highlight. ``highlight`` names the series in Focus when
    there is a series, otherwise the names: Few, *Now You See It* (2009), the data that matters
    in a strong color and the rest in Context gray. The chart carries the gestalt theme for the
    background ``use_theme()`` chose.

    ``small_multiples=True`` without a ``series`` is refused, since it draws a panel per series;
    so is a series column holding missing values, since a series is named by its value: a date
    by its day, and its time unless that is midnight.
    """
    table = read_table("dots", data, [x, y], series, highlight, small_multiples=small_multiples)
    data = table.data
    _require_names_on_y(data, x, y)
    require_one_row_per("dots", data, [y] if series is None else [y, series])
    require_numbers("dots", data, [x])
    look = active_look()
    ink, strong = look.ink, look.highlight
    rows = _rows(data, x, y)
    colored = y if series is None else series
    focus = table.focus(colored, categories(data[colored]))
    data, one_color = in_focus(data, colored, focus)

    def panel(frame: pd.DataFrame, last: bool, color: dict[str, Any]) -> alt.LayerChart:
        """The dots of ``frame``, the x axis labelled only on the ``last`` panel."""
        position = alt.X(
            x,
            type="quantitative",
            scale=alt.Scale(zero=False, padding=SPACING[1]),  # the end dots clear the axes
            axis=alt.Axis(labels=last, title=x if last else None),
        )
        names = alt.Y(
            y,
            type="nominal",
            sort=rows,
            title=None,
            axis=alt.Axis(
                domain=False,
                labelColor=ink,
                grid=True,
                gridColor=CONTEXT_GRAY,
                gridOpacity=GRID_OPACITY,
                gridDash=[1, SPACING[0] - 1],
            ),
        )
        drawn = (
            alt.Chart(frame)
            .mark_circle(size=DOT_SIZE, opacity=1, color=strong)
            .encode(x=position, y=names, **color)
        )
        chart: alt.LayerChart = alt.layer(drawn).properties(
            width="container", height=alt.Step(ROW_STEP)
        )
        return chart

    if series is None:
        return checked("dots", panel(data, True, one_color), title, "dot plots")
    groups = categories(data[series])

    def multiples() -> alt.VConcatChart:
        """One titled panel per series, stacked."""
        last = len(groups) - 1
        return titled(
            (group, panel(data[data[series] == group], i == last, one_color))
            for i, group in enumerate(groups)
        )

    if small_multiples:
        return checked("dots", multiples(), title, "small multiples")
    order = _legend_order(data, x, y, series, rows[0])
    return told_apart(
        "dots",
        series,
        order,
        focus,
        title,
        "dot plots",
        together=lambda color: panel(data, True, color),
        apart=multiples,
    )


def _require_names_on_y(data: pd.DataFrame, x: str, y: str) -> None:
    """Refuse dates, numbers on y, and names on x (ADR 0008)."""
    if field_type(data[y]) == "temporal":
        raise GestaltError(f"dots() compares named things: {y!r} holds dates; use lines().")
    if field_type(data[y]) != "quantitative":
        return
    if field_type(data[x]) == "quantitative":
        raise GestaltError(
            f"dots() draws a quantity against names: {x!r} and {y!r} both hold numbers; "
            f"convert {y!r} to text."
        )
    raise GestaltError(f"dots() draws names down the y axis: {x!r} holds names; swap x and y.")


def _rows(data: pd.DataFrame, x: str, y: str) -> list[Any]:
    """The names, top to bottom: an ordered category in its own order, else by median."""
    column = data[y]
    if is_ordered(column):
        return categories(column)
    return by_median(data, y, x)


def _legend_order(data: pd.DataFrame, x: str, y: str, series: str, first: Any) -> list[Any]:
    """The series in the order their dots sit on the ``first`` row, left to right.

    Any series missing from it follows, in the order of the data.
    """
    on_first: list[Any] = data[data[y] == first].sort_values(x, kind="stable")[series].tolist()
    return on_first + [s for s in categories(data[series]) if s not in on_first]
