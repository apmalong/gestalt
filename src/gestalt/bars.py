"""The bars Form: magnitudes as bars from zero, names down y and time along x (ADR 0008)."""

import json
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
    require_one_row_per,
)
from gestalt.form import finished, verified
from gestalt.palettes import CONTEXT_GRAY
from gestalt.palettes import highlight as highlight_color
from gestalt.theme import INK, SPACING, active_background

BAR_WIDTH = SPACING[2]
"""Thickness of a bar, in px. Few, *Show Me the Numbers* (2nd ed., 2012): bars are wider than
the gaps between them, so the eye reads the bars rather than the gaps."""
BAR_GAP = SPACING[1]
"""Space between two bars, in px: half a bar, within Few's range (*Show Me the Numbers*, 2nd ed.,
2012) and a step of the Spacing scale (ADR 0004)."""
HEIGHT = 300
"""The plot's height in px when the bars stand vertically; its width fills the container. The
same as ``lines.HEIGHT``, so a bar chart over time sits beside a line chart: gestalt's own."""
GRID_OPACITY = 0.3
"""Opacity of the value axis' gridlines over Context gray: light enough to recede behind the bars,
as Few asks of any gridline (*Show Me the Numbers*, 2nd ed., 2012); the value is gestalt's own."""


Role = Literal["names", "time", "quantity"]


def bars(
    data: pd.DataFrame,
    x: str,
    y: str,
    series: str | None = None,
    highlight: Value | Sequence[Value] | None = None,
    small_multiples: bool = False,
    title: str | None = None,
) -> alt.LayerChart:
    """A bar chart of ``x`` for each name in ``y``, or of ``y`` over the dates in ``x``, each bar
    starting at zero.

    Cleveland & McGill, "Graphical perception" (1984): a bar's message is its length, judged
    from a common baseline, so every bar starts at zero, and a zero rule in ink marks it. Names
    run down the y axis, so each reads level at any length, and dates or an ordered category
    run along x, so time reads left to right (ADR 0008); the other way round is refused. Names
    sort by value, largest first, so their order is their rank (Few, *Show Me the Numbers*, 2nd
    ed., 2012); dates and ordered categories keep their own order. Horizontal bars take
    ``BAR_WIDTH`` px each with ``BAR_GAP`` px between them, so the chart grows with the bars;
    vertical bars share ``HEIGHT`` px, in the same proportion. The width fills the container.
    ``data`` has one row per name or date: aggregate first. ``series`` is drawn only as small
    multiples, since bars side by side in groups crowd each other.

    Every bar takes one color, the Highlight, since color says nothing more about it.
    ``highlight`` names the bars in Focus: Few, *Now You See It* (2009), draw the data that
    matters in a strong color and the rest in Context gray.
    The chart carries the gestalt theme for the background ``use_theme()`` chose.
    """
    require_columns("bars", data, [x, y] if series is None else [x, y, series])
    if series is not None and not small_multiples:
        raise ValueError(
            f"bars() draws a series as small multiples: series={series!r} was given alone; "
            "pass small_multiples=True."
        )
    horizontal = _horizontal(data, x, y)
    named, value = (y, x) if horizontal else (x, y)
    require_one_row_per("bars", data, [named])
    require_numbers("bars", data, [value])
    background = active_background()
    ink = INK[background]
    band = alt.Scale(paddingInner=BAR_GAP / (BAR_WIDTH + BAR_GAP))
    length: dict[str, Any] = {
        "field": value,
        "type": "quantitative",
        "scale": alt.Scale(zero=True),
        "axis": alt.Axis(grid=True, gridColor=CONTEXT_GRAY, gridOpacity=GRID_OPACITY),
    }
    if horizontal:
        order = list(data.sort_values(value, ascending=False, kind="stable")[named])
        names = alt.Y(
            named,
            type="nominal",
            sort=order,
            title=None,
            scale=band,
            axis=alt.Axis(domain=False, labelColor=ink),
        )
        encoding: dict[str, Any] = {"x": alt.X(**length), "y": names}
        zero = alt.Chart().mark_rule(color=ink).encode(x=alt.datum(0))
        size: dict[str, Any] = {"height": alt.Step(BAR_WIDTH + BAR_GAP)}
    else:
        encoding = {"x": _along(data[named], band), "y": alt.Y(**length)}
        zero = alt.Chart().mark_rule(color=ink).encode(y=alt.datum(0))
        size = {"height": HEIGHT}
    strong = highlight_color(background == "dark")
    if highlight is not None:
        focus = highlighted("bars", highlight, categories(data[named]), named)
        in_focus = f"indexof({json.dumps(focus)}, datum[{json.dumps(named)}]) >= 0"
        encoding["color"] = alt.condition(in_focus, alt.value(strong), alt.value(CONTEXT_GRAY))
    drawn = alt.Chart(data).mark_bar(color=strong).encode(**encoding)
    chart = alt.layer(drawn, zero).properties(width="container", **size)
    return verified(finished(chart, title), "bars() draws only bar charts that pass check()")


def _role(column: pd.Series) -> Role:
    """What a column holds, for bars: dates and ordered categories are time, numbers quantity,
    and anything else names."""
    if isinstance(column.dtype, pd.CategoricalDtype) and column.cat.ordered:
        return "time"
    kind = field_type(column)
    return "time" if kind == "temporal" else "quantity" if kind == "quantitative" else "names"


def _horizontal(data: pd.DataFrame, x: str, y: str) -> bool:
    """Whether the bars lie along x (names on y) rather than stand along it (time on x); data the
    other way round is refused (ADR 0008)."""
    across, down = _role(data[x]), _role(data[y])
    if across == "names" and down == "quantity":
        raise ValueError(f"bars() draws names down the y axis: {x!r} holds names; swap x and y.")
    if across == "quantity" and down == "quantity":
        raise ValueError(
            f"bars() draws a quantity against names or dates: {x!r} and {y!r} both hold numbers; "
            "convert one to text or dates."
        )
    if across == "quantity" and down == "time":
        raise ValueError(f"bars() draws time along the x axis: {y!r} holds dates; swap x and y.")
    return down == "names"


def _along(column: pd.Series, band: alt.Scale) -> alt.X:
    """The x encoding of a time column: dates by the unit they step in, or an ordered category in
    its own order, each a band in order."""
    name = str(column.name)
    if field_type(column) != "temporal":
        return alt.X(
            name,
            type="ordinal",
            sort=categories(column),
            title=None,
            scale=band,
            axis=alt.Axis(labelAngle=0, domain=False),
        )
    return alt.X(
        name,
        type="ordinal",
        timeUnit=_time_unit(column),
        title=None,
        scale=band,
        axis=alt.Axis(labelAngle=0, labelOverlap=True, domain=False),
    )


def _time_unit(dates: pd.Series) -> Literal["year", "yearmonth", "yearmonthdate"]:
    """The unit the dates step in: years, months or days, from the smallest step between them."""
    steps = dates.drop_duplicates().sort_values().diff().dropna()
    smallest = steps.min() if len(steps) else pd.Timedelta(days=365)
    if smallest >= pd.Timedelta(days=365):
        return "year"
    if smallest >= pd.Timedelta(days=28):
        return "yearmonth"
    return "yearmonthdate"
