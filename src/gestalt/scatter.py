"""The scatter Form: points placed by two quantities, framed by Tufte's range frame (ADR 0009)."""

from collections.abc import Sequence
from typing import Any

import altair as alt
import pandas as pd

from gestalt.errors import GestaltError
from gestalt.fields import (
    Value,
    categories,
    dates_as_names,
    drawn_columns,
    field_type,
    highlighted,
    require_finite,
    require_numbers,
    require_series,
    require_series_values,
)
from gestalt.form import (
    HEIGHT,
    SMALL_MULTIPLES_INSTEAD,
    fallen_back,
    finished,
    too_many_colors,
    verified,
)
from gestalt.palettes import highlight as highlight_color
from gestalt.range_frame import frame, framed_axis
from gestalt.series import in_focus, series_color
from gestalt.small_multiples import PANEL_HEIGHT, stacked
from gestalt.theme import INK, SPACING, active_background

POINT_SIZE = SPACING[1] ** 2
"""Area of a point, in px²: 8px across, so an open circle reads as a mark rather than a speck.
Cleveland, *The Elements of Graphing Data* (1985), draws open circles large enough to tell apart
where they overlap; the size is gestalt's own, the same as ``dots.DOT_SIZE``."""

_REFUSAL = "scatter() draws only scatter plots that pass check()"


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
    data = drawn_columns("scatter", data, [x, y] if series is None else [x, y, series])
    require_series("scatter", series, highlight=highlight, small_multiples=small_multiples)
    require_series_values("scatter", data, series)
    data, highlight = dates_as_names(data, series, highlight, [x, y])
    for field in (x, y):
        if field_type(data[field]) == "temporal":
            raise GestaltError(
                f"scatter() places points by two quantities: {field!r} holds dates; use lines()."
            )
    require_numbers("scatter", data, [x, y])
    background = active_background()
    ink, strong = INK[background], highlight_color(background == "dark")

    def panel(
        rows: pd.DataFrame,
        color: dict[str, Any],
        height: int,
        labelled: bool = True,
        suffix: str = "",
    ) -> alt.LayerChart:
        """The points of ``rows`` with their range frames, the x axis labelled if
        ``labelled``; ``suffix`` tells apart the frames of several panels."""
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
        return verified(finished(panel(data, {}, HEIGHT), title, "scatter"), _REFUSAL)
    groups = categories(data[series])
    focus = None if highlight is None else highlighted("scatter", highlight, groups, series)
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
        panels = [
            panel(
                data[data[series] == group],
                one_color,
                PANEL_HEIGHT,
                labelled=i == len(groups) - 1,
                suffix=f"_{i}",
            ).properties(title=alt.TitleParams(str(group), anchor="start", color=ink))
            for i, group in enumerate(groups)
        ]
        return stacked(panels)

    if small_multiples:
        return verified(
            finished(multiples(), title, "scatter"),
            "scatter() draws only small multiples that pass check()",
        )
    colored = groups if focus is None else [g for g in groups if g in focus]
    refusal = too_many_colors("scatter", colored, highlighted=focus is not None)
    if refusal is not None and focus is not None:
        raise GestaltError(refusal)
    if refusal is not None:
        return fallen_back(
            finished(multiples(), title, "scatter"), refusal, SMALL_MULTIPLES_INSTEAD
        )
    color = series_color(series, groups, colored)
    return verified(finished(panel(data, {"color": color}, HEIGHT), title, "scatter"), _REFUSAL)


def _placed(rows: pd.DataFrame, field: str, labelled: bool) -> dict[str, Any]:
    """``field`` along one axis, framed to the extent of ``rows``; a field with no extent, all
    missing or infinite, is refused."""
    values = rows[field]
    if values.isna().all():
        raise GestaltError(
            f"scatter() places points by two quantities: {field!r} holds no values; pick a "
            "column that does."
        )
    require_finite("scatter", "places points by", rows, [field])
    return framed_axis(field, float(values.min()), float(values.max()), field, labelled)
