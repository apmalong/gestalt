"""The bars Form: magnitudes as bars from zero, names down y and time along x (ADR 0008)."""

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
PANEL_HEIGHT = 3 * SPACING[3]
"""The plot's height in px of each panel of vertical bars drawn as small multiples: short enough
to stack several on a screen, tall enough to compare bars well past the 24px of
``check()``'s panel height rule: gestalt's own."""
GRID_OPACITY = 0.3
"""Opacity of the value axis' gridlines over Context gray: light enough to recede behind the bars,
as Few asks of any gridline (*Show Me the Numbers*, 2nd ed., 2012); the value is gestalt's own."""


Role = Literal["names", "time", "quantity"]

_FOCUS = "gestalt_focus"
"""The data column that marks each bar in Focus, which takes the Highlight."""


def bars(
    data: pd.DataFrame,
    x: str,
    y: str,
    series: str | None = None,
    highlight: Value | Sequence[Value] | None = None,
    small_multiples: bool = False,
    title: str | None = None,
) -> alt.LayerChart | alt.VConcatChart:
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
    ``data`` has one row per name or date (and series): aggregate first.

    ``series`` is drawn only as small multiples (``small_multiples=True``), since bars grouped
    side by side crowd each other: one panel per series, titled with its name, stacked so each
    fills the container's width, on shared scales so the panels compare (Tufte, *Envisioning
    Information*, 1990; ADR 0007). Names keep one order in every panel, by their median across
    the series, largest first (Cleveland, *Visualizing Data*, 1993); the axis along x is labelled
    under the last panel only.

    Every bar takes one color, the Highlight, since color says nothing more about it.
    ``highlight`` names the bars in Focus, or the series in Focus when there is one: Few, *Now
    You See It* (2009), draw the data that matters in a strong color and the rest in Context
    gray. The chart carries the gestalt theme for the background ``use_theme()`` chose.
    """
    require_columns("bars", data, [x, y] if series is None else [x, y, series])
    if series is not None and not small_multiples:
        raise ValueError(
            f"bars() draws a series as small multiples: series={series!r} was given alone; "
            "pass small_multiples=True."
        )
    horizontal = _horizontal(data, x, y)
    named, value = (y, x) if horizontal else (x, y)
    require_one_row_per("bars", data, [named] if series is None else [named, series])
    require_numbers("bars", data, [value])
    background = active_background()
    ink = INK[background]
    colored = named if series is None else series
    if highlight is not None:
        focus = highlighted("bars", highlight, categories(data[colored]), colored)
        data = data.assign(**{_FOCUS: data[colored].isin(focus)})
    band = alt.Scale(paddingInner=BAR_GAP / (BAR_WIDTH + BAR_GAP))
    # Every panel lists the names in one order: by their median across the series, which is each
    # bar's own value when there is no series (Cleveland, *Visualizing Data*, 1993).
    medians = data.groupby(named, sort=False, observed=True)[value].median()
    order = list(medians.sort_values(ascending=False, kind="stable").index)
    # The axis a bar's length is read on, and the one its name or date sits on.
    across, down = ("x", "y") if horizontal else ("y", "x")
    zero = alt.Chart().mark_rule(color=ink).encode(**{across: alt.datum(0)})
    color: dict[str, Any] = {}
    if highlight is not None:
        strong = alt.value(highlight_color(background == "dark"))
        color["color"] = alt.condition(f"datum.{_FOCUS}", strong, alt.value(CONTEXT_GRAY))

    def panel(rows: pd.DataFrame, last: bool, height: Any) -> alt.LayerChart:
        """The bars of ``rows``, the axis along x labelled only on the ``last`` panel."""
        labelled = last or not horizontal  # vertical bars read their numbers on every panel
        length = {
            across: {
                "field": value,
                "type": "quantitative",
                "scale": {"zero": True},
                "axis": {
                    "grid": True,
                    "gridColor": CONTEXT_GRAY,
                    "gridOpacity": GRID_OPACITY,
                    "labels": labelled,
                    "title": value if labelled else None,
                },
            }
        }
        place = {down: _place(data[named], horizontal, order, band, ink, last)}
        drawn = alt.Chart(rows).mark_bar(color=highlight_color(background == "dark"))
        bars_drawn = drawn.encode(**length, **place, **color)
        layered: alt.LayerChart = alt.layer(bars_drawn, zero).properties(
            width="container", height=height
        )
        return layered

    step = alt.Step(BAR_WIDTH + BAR_GAP)
    if series is None:
        chart = panel(data, last=True, height=step if horizontal else HEIGHT)
        return verified(finished(chart, title), "bars() draws only bar charts that pass check()")
    groups = categories(data[series])
    stacked = [
        panel(
            data[data[series] == group], i == len(groups) - 1, step if horizontal else PANEL_HEIGHT
        ).properties(title=alt.TitleParams(str(group), anchor="start", color=ink))
        for i, group in enumerate(groups)
    ]
    # The panels, names and axes included, fit the container's width (as in ``lines``).
    multiples: alt.VConcatChart = (
        alt.vconcat(*stacked, spacing=SPACING[2])
        .resolve_scale(x="shared", y="shared")
        .properties(autosize=alt.AutoSizeParams(type="fit-x", contains="padding"))
    )
    return verified(
        finished(multiples, title), "bars() draws only small multiples that pass check()"
    )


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


def _place(
    column: pd.Series, horizontal: bool, order: list[Any], band: alt.Scale, ink: str, last: bool
) -> dict[str, Any]:
    """Where each bar stands: a name down y, in ``order``, in ink; or a date or ordered category
    along x in its own order, labelled under the ``last`` panel only. No axis line: the zero
    rule and the bars carry the baseline (Tufte, *The Visual Display of Quantitative
    Information*, 1983: erase non-data ink)."""
    place: dict[str, Any] = {
        "field": str(column.name),
        "title": None,
        "scale": band.to_dict(),
        "axis": {"domain": False},
    }
    if horizontal:
        return place | {
            "type": "nominal",
            "sort": order,
            "axis": {"domain": False, "labelColor": ink},
        }
    place["type"] = "ordinal"
    place["axis"] |= {"labelAngle": 0, "labelOverlap": True, "labels": last}
    if field_type(column) == "temporal":
        return place | {"timeUnit": _time_unit(column)}
    return place | {"sort": categories(column)}


def _time_unit(dates: pd.Series) -> Literal["year", "yearmonth", "yearmonthdate"]:
    """The unit the dates step in: years, months or days, from the smallest step between them."""
    steps = dates.drop_duplicates().sort_values().diff().dropna()
    smallest = steps.min() if len(steps) else pd.Timedelta(days=365)
    if smallest >= pd.Timedelta(days=365):
        return "year"
    if smallest >= pd.Timedelta(days=28):
        return "yearmonth"
    return "yearmonthdate"
