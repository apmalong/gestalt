"""The scatter Form: points placed by two quantities, framed by Tufte's range frame (ADR 0009)."""

from collections.abc import Sequence
from typing import Any

import altair as alt
import pandas as pd

from gestalt.errors import GestaltError
from gestalt.fields import (
    Value,
    categories,
    field_type,
    read_table,
    require_finite,
    require_numbers,
)
from gestalt.form import HEIGHT, checked
from gestalt.range_frame import frame, framed_axis
from gestalt.series import in_focus, told_apart
from gestalt.small_multiples import PANEL_HEIGHT, titled
from gestalt.theme import SPACING, active_look

POINT_SIZE = SPACING[1] ** 2
"""Area of a point, in px²: 8px across, so an open circle reads as a mark rather than a speck.
Cleveland, *The Elements of Graphing Data* (1985), draws open circles large enough to tell apart
where they overlap; the size is gestalt's own, the same as ``dots.DOT_SIZE``."""


def scatter(
    data: pd.DataFrame,
    x: str,
    y: str,
    *,
    series: str | None = None,
    highlight: Value | Sequence[Value] | None = None,
    small_multiples: bool = False,
    title: str | None = None,
) -> alt.LayerChart | alt.VConcatChart:
    """A scatter plot of ``y`` against ``x``, one open circle per row.

    Points are open circles, so points that overlap stay visible through each other
    (Cleveland, *The Elements of Graphing Data*, 1985). Each axis is a range frame: its line
    runs only from the data's lowest value to its highest, so the frame itself shows the data's
    extent, and the scale spans the data rather than zero (Tufte, *The Visual Display of
    Quantitative Information*, 2nd ed., 2001, pp. 130-132; ADR 0009). ``SPACING[1]`` px of
    padding keeps the outermost points clear of the frame, and the axes label only values
    inside the data's range. Dates are refused: points over time are a line chart without its
    line.

    With a ``series``, each series takes its categorical color, named by a legend above the
    plot in the order the data gives them. Points carry no labels: Wilke, *Fundamentals of Data
    Visualization* (2019), ch. 20, labels a scatter plot's groups rather than its points, and the
    legend names the groups. More series than the palette has colors are drawn as small
    multiples instead, with a ``FallbackWarning`` (ADR 0006, 0007); ``small_multiples=True``
    asks for them: one titled panel per series, ``PANEL_HEIGHT`` px tall, stacked on shared
    scales, each framed to its own points.

    ``highlight`` names the series in Focus, in color, and leaves the rest in Context gray (Few,
    *Now You See It*, 2009); without a series there is nothing to name, and it is refused. The
    chart carries the gestalt theme for the background ``use_theme()`` chose.

    ``small_multiples=True`` without a ``series`` is refused, since it draws a panel per series;
    so is a series column holding missing values, since a series is named by its value: a date
    by its day, and its time unless that is midnight.
    """
    table = read_table(
        "scatter",
        data,
        [x, y],
        series,
        highlight,
        names_series=True,
        small_multiples=small_multiples,
    )
    data = table.data
    for field in (x, y):
        if field_type(data[field]) == "temporal":
            raise GestaltError(
                f"scatter() places points by two quantities: {field!r} holds dates; use lines()."
            )
    require_numbers("scatter", data, [x, y])
    look = active_look()
    ink, strong = look.ink, look.highlight

    def panel(
        rows: pd.DataFrame,
        color: dict[str, Any],
        height: int,
        labelled: bool = True,
        suffix: str = "",
    ) -> alt.LayerChart:
        """The points of ``rows`` with their range frames.

        The x axis is labelled if ``labelled``; ``suffix`` tells apart the frames of several panels.
        """
        drawn = (
            alt.Chart(rows)
            .mark_point(shape="circle", filled=False, size=POINT_SIZE, opacity=1, color=strong)
            .encode(x=_placed(rows, x, labelled), y=_placed(rows, y, True), **color)
        )
        frames = [frame(rows, x, x, "x", ink, suffix), frame(rows, y, y, "y", ink, suffix)]
        chart: alt.LayerChart = alt.layer(drawn, *frames).properties(
            width="container", height=height
        )
        return chart

    if series is None:
        return checked("scatter", panel(data, {}, HEIGHT), title, "scatter plots")
    groups = categories(data[series])
    focus = table.focus(series, groups)
    data, one_color = in_focus(data, series, focus)

    def multiples() -> alt.VConcatChart:
        """One titled panel per series, stacked; a series with no values has none to draw."""
        placed = data.groupby(series, observed=False)[list(dict.fromkeys([x, y]))].count()
        empty = [group for group in groups if placed.loc[group].min() == 0]
        if empty:
            raise GestaltError(
                f"scatter() draws a Panel per series: {', '.join(map(str, empty))} has no values; "
                "drop it from the data."
            )
        last = len(groups) - 1
        return titled(
            (
                group,
                panel(
                    data[data[series] == group],
                    one_color,
                    PANEL_HEIGHT,
                    labelled=i == last,
                    suffix=f"_{i}",
                ),
            )
            for i, group in enumerate(groups)
        )

    if small_multiples:
        return checked("scatter", multiples(), title, "small multiples")
    return told_apart(
        "scatter",
        series,
        groups,
        focus,
        title,
        "scatter plots",
        together=lambda color: panel(data, color, HEIGHT),
        apart=multiples,
    )


def _placed(rows: pd.DataFrame, field: str, labelled: bool) -> dict[str, Any]:
    """``field`` along one axis, framed to the extent of ``rows``.

    A field with no extent, all missing or infinite, is refused.
    """
    values = rows[field]
    if values.isna().all():
        raise GestaltError(
            f"scatter() places points by two quantities: {field!r} holds no values; pick a "
            "column that does."
        )
    require_finite("scatter", "places points by", rows, [field])
    return framed_axis(field, float(values.min()), float(values.max()), field, labelled)
