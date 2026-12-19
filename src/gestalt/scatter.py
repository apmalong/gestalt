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
from gestalt.layout import FRAME
from gestalt.palettes import CONTEXT_GRAY, categorical
from gestalt.palettes import highlight as highlight_color
from gestalt.small_multiples import stacked
from gestalt.theme import INK, SPACING, active_background

POINT_SIZE = SPACING[1] ** 2
"""Area of a point, in px²: 8px across, as ``dots`` draws its dots."""
HEIGHT = 300
"""The plot's height in px; its width fills the container. The same as ``lines.HEIGHT``."""
PANEL_HEIGHT = 150
"""The plot's height in px in each of several small multiples: half of ``HEIGHT``, so a few
stack within a screen. gestalt's own choice."""

_FOCUS = "gestalt_focus"
"""The data column that marks each point in Focus."""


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
    padding keeps the outermost points clear of the frame. Dates are refused: points over time
    are a line chart without its line.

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
        frame: pd.DataFrame, color: dict[str, Any], height: int, last: bool = True, name: str = ""
    ) -> alt.LayerChart:
        """The points of ``frame`` with their range frames, the x axis labelled if ``last``; one
        of several panels names its frames apart with ``name``, since Vega-Lite draws marks of
        one name as one."""
        drawn = (
            alt.Chart(frame)
            .mark_point(shape="circle", filled=False, size=POINT_SIZE, opacity=1, color=strong)
            .encode(x=_placed(x, last), y=_placed(y, True), **color)
        )
        chart: alt.LayerChart = alt.layer(
            drawn, _frame(frame, x, "x", ink, name), _frame(frame, y, "y", ink, name)
        ).properties(width="container", height=height)
        return chart

    if series is None:
        return verified(
            finished(panel(data, {}, HEIGHT), title),
            "scatter() draws only scatter plots that pass check()",
        )
    groups = categories(data[series])
    focus = None if highlight is None else highlighted("scatter", highlight, groups, series)
    if focus is not None:
        data = data.assign(**{_FOCUS: data[series].isin(focus)}).sort_values(_FOCUS, kind="stable")
    single = alt.condition(f"datum.{_FOCUS}", alt.value(strong), alt.value(CONTEXT_GRAY))
    one_color: dict[str, Any] = {} if focus is None else {"color": single}

    def multiples() -> alt.VConcatChart:
        """One titled panel per series, stacked."""
        return stacked(
            [
                panel(
                    data[data[series] == group],
                    one_color,
                    PANEL_HEIGHT,
                    i == len(groups) - 1,
                    f"_{i}",
                ).properties(title=alt.TitleParams(str(group), anchor="start", color=ink))
                for i, group in enumerate(groups)
            ]
        )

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
    palette = dict(zip(colored, categorical(background == "dark").colors, strict=False))
    legend = alt.Legend(
        orient="top", direction="horizontal", title=None, values=colored, labelColor=ink
    )
    color = alt.Color(
        series,
        type="nominal",
        scale=alt.Scale(domain=groups, range=[palette.get(g, CONTEXT_GRAY) for g in groups]),
        legend=legend,
    )
    return verified(
        finished(panel(data, {"color": color}, HEIGHT), title),
        "scatter() draws only scatter plots that pass check()",
    )


def _placed(field: str, labelled: bool) -> dict[str, Any]:
    """A quantity along one axis: a scale spanning the data, padded so the outermost points
    clear the frame, and no axis line, since the range frame draws it. Vega's nice ticks fall
    inside the data's range, since the scale is not rounded out (ADR 0009). Labelled only if
    ``labelled``."""
    return {
        "field": field,
        "type": "quantitative",
        "scale": {"zero": False, "nice": False, "padding": SPACING[1]},
        "axis": {
            "domain": False,
            "grid": False,
            "labels": labelled,
            "title": field if labelled else None,
        },
    }


def _frame(
    data: pd.DataFrame, field: str, axis: Literal["x", "y"], ink: str, suffix: str = ""
) -> alt.Chart:
    """The range frame along ``axis``: a rule in ink from the smallest value of ``field`` to the
    largest, at the plot's bottom (x) or left (y) edge, named for ``check()`` (ADR 0009), with
    ``suffix`` after the axis."""
    across = {"y": alt.value("height")} if axis == "x" else {"x": alt.value(0)}
    ends = {axis: f"min({field}):Q", f"{axis}2": f"max({field})"}
    frame: alt.Chart = (
        alt.Chart(data)
        .mark_rule(color=ink)
        .encode(**ends, **across)
        .properties(name=f"{FRAME}_{axis}{suffix}")
    )
    return frame
