"""The scatter Form: points placed by two quantities, framed by Tufte's range frame (ADR 0009)."""

from collections.abc import Sequence
from typing import Any, Literal

import altair as alt
import pandas as pd

from gestalt.fields import (
    Value,
    categories,
    field_type,
    highlighted,
    require_columns,
    require_numbers,
)
from gestalt.form import (
    SMALL_MULTIPLES_INSTEAD,
    fallen_back,
    finished,
    too_many_colors,
    verified,
)
from gestalt.layout import frame_name
from gestalt.palettes import highlight as highlight_color
from gestalt.series import in_focus, series_color
from gestalt.small_multiples import stacked
from gestalt.theme import INK, SPACING, active_background

POINT_SIZE = SPACING[1] ** 2
"""Area of a point, in px²: 8px across, so an open circle reads as a mark rather than a speck.
Cleveland, *The Elements of Graphing Data* (1985), draws open circles large enough to tell apart
where they overlap; the size is gestalt's own, the same as ``dots.DOT_SIZE``."""
HEIGHT = 300
"""The plot's height in px; its width fills the container. gestalt's own, the same as
``lines.HEIGHT``, so a scatter plot sits beside a line chart."""
PANEL_HEIGHT = 150
"""The plot's height in px in each of several small multiples: half of ``HEIGHT``, so a few
stack within a screen. gestalt's own choice."""
TICK_COUNT = 5
"""About how many ticks an axis takes: few, since the range frame already shows the data's
extent and a scatter plot is read for its shape (Tufte, *The Visual Display of Quantitative
Information*, 2nd ed., 2001, p. 130, keeps a range frame's ticks sparse). gestalt's own number."""

_REFUSAL = "scatter() draws only scatter plots that pass check()"


def scatter(
    data: pd.DataFrame,
    x: str,
    y: str,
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
    """
    require_columns("scatter", data, [x, y] if series is None else [x, y, series])
    for field in (x, y):
        if field_type(data[field]) == "temporal":
            raise ValueError(
                f"scatter() places points by two quantities: {field!r} holds dates; use lines()."
            )
    require_numbers("scatter", data, [x, y])
    if highlight is not None and series is None:
        raise ValueError(
            "scatter() puts a series in Focus: highlight= was given without series=; pass series=."
        )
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
            .encode(x=_placed(rows[x], labelled), y=_placed(rows[y], True), **color)
        )
        frames = [_frame(rows, x, "x", ink, suffix), _frame(rows, y, "y", ink, suffix)]
        chart: alt.LayerChart = alt.layer(drawn, *frames).properties(
            width="container", height=height
        )
        return chart

    if series is None:
        return verified(finished(panel(data, {}, HEIGHT), title), _REFUSAL)
    groups = categories(data[series])
    focus = None if highlight is None else highlighted("scatter", highlight, groups, series)
    data, one_color = in_focus(data, series, focus)

    def multiples() -> alt.VConcatChart:
        """One titled panel per series, stacked."""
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
            finished(multiples(), title), "scatter() draws only small multiples that pass check()"
        )
    colored = groups if focus is None else [g for g in groups if g in focus]
    refusal = too_many_colors("scatter", colored, highlighted=focus is not None)
    if refusal is not None and focus is not None:
        raise ValueError(refusal)
    if refusal is not None:
        return fallen_back(finished(multiples(), title), refusal, SMALL_MULTIPLES_INSTEAD)
    color = series_color(series, groups, colored)
    return verified(finished(panel(data, {"color": color}, HEIGHT), title), _REFUSAL)


def _placed(values: pd.Series, labelled: bool) -> dict[str, Any]:
    """A quantity along one axis: a scale spanning the data, padded so the outermost points
    clear the frame, and no axis line, since the range frame draws it. The padding widens the
    scale past the data, so labels outside the data's range are left blank (ADR 0009); the theme
    draws no tick marks. Labelled only if ``labelled``."""
    low, high = float(values.min()), float(values.max())
    outside = f"datum.value < {low!r} || datum.value > {high!r}"
    return {
        "field": str(values.name),
        "type": "quantitative",
        "scale": {"zero": False, "nice": False, "padding": SPACING[1]},
        "axis": {
            "domain": False,
            "grid": False,
            "tickCount": TICK_COUNT,
            "labelExpr": f"{outside} ? '' : datum.label",
            "labels": labelled,
            "title": str(values.name) if labelled else None,
        },
    }


def _frame(
    data: pd.DataFrame, field: str, axis: Literal["x", "y"], ink: str, suffix: str = ""
) -> alt.Chart:
    """The range frame along ``axis``: a rule in ink from the smallest value of ``field`` to the
    largest, at the plot's bottom (x) or left (y) edge, named for ``check()`` (ADR 0009)."""
    across = {"y": alt.value("height")} if axis == "x" else {"x": alt.value(0)}
    ends = {
        axis: {"field": field, "aggregate": "min", "type": "quantitative"},
        f"{axis}2": {"field": field, "aggregate": "max"},
    }
    frame: alt.Chart = (
        alt.Chart(data)
        .mark_rule(color=ink)
        .encode(**ends, **across)
        .properties(name=frame_name(axis, suffix))
    )
    return frame
