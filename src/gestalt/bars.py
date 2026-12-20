"""The bars Form: magnitudes as bars from zero, names down y and time along x (ADR 0008)."""

from collections.abc import Sequence
from typing import Any, Literal

import altair as alt
import pandas as pd

from gestalt.fields import (
    Value,
    by_median,
    categories,
    field_type,
    highlighted,
    require_columns,
    require_numbers,
    require_one_row_per,
    require_series,
    require_series_values,
    require_small_multiples,
)
from gestalt.form import finished, verified
from gestalt.palettes import CONTEXT_GRAY
from gestalt.palettes import highlight as highlight_color
from gestalt.small_multiples import ROW_GAP, ROW_HEIGHT, ends_at_right, named_at_left, stacked
from gestalt.theme import GRID_OPACITY, INK, SPACING, active_background

BAR_WIDTH = SPACING[2]
"""Thickness of a bar, in px. Few, *Show Me the Numbers* (2nd ed., 2012): bars are wider than
the gaps between them, so the eye reads the bars rather than the gaps."""
BAR_GAP = SPACING[1]
"""Space between two bars, in px: half a bar, within Few's range (*Show Me the Numbers*, 2nd ed.,
2012) and a step of the Spacing scale (ADR 0004)."""
HEIGHT = 300
"""The plot's height in px when the bars stand vertically; its width fills the container. The
same as ``lines.HEIGHT``, so a bar chart over time sits beside a line chart: gestalt's own."""


Role = Literal["names", "time", "quantity"]

_FOCUS = "gestalt_focus"
"""The data column that marks each bar in Focus, which takes the Highlight."""


def bars(
    data: pd.DataFrame,
    x: str,
    y: str,
    *,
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
    side by side crowd each other, in the pattern of ``lines``' sparklines (ADR 0007): stacked on
    shared scales so they compare (Tufte, *Envisioning Information*, 1990), each series named at
    its left, in Context gray unless in Focus, the axis along x drawn under the last only. Bars
    over time become one ``ROW_HEIGHT`` row per series, Tufte's sparkbars (*Beautiful
    Evidence*, 2006), their numbers at the right of the first row only. Horizontal bars keep a
    panel per series, its name beside the panel's first bar, the names in one order in every
    panel, by their median across the series, largest first (Cleveland, *Visualizing Data*,
    1993).

    A bar chart takes one color, the Highlight, since color says nothing more about it.
    ``highlight`` names the bars in Focus, or the series in Focus when there is one: Few, *Now
    You See It* (2009), draw the data that matters in a strong color and the rest in Context
    gray. The chart carries the gestalt theme for the background ``use_theme()`` chose.

    ``small_multiples=True`` without a ``series`` is refused, since it draws a panel per series;
    so is a series column holding missing values, since a series is named by its value.
    """
    require_columns("bars", data, [x, y] if series is None else [x, y, series])
    require_small_multiples("bars", series, small_multiples)
    require_series("bars", series, small_multiples=small_multiples)
    require_series_values("bars", data, series)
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
    order = by_median(data, named, value)  # one order in every panel
    # The axis a bar's length is read on, and the one its name or date sits on.
    across, down = ("x", "y") if horizontal else ("y", "x")
    zero = alt.Chart().mark_rule(color=ink).encode(**{across: alt.datum(0)})
    # Small multiples are context until a series is put in Focus, as sparklines are.
    color: dict[str, Any] = {} if series is None else {"color": alt.value(CONTEXT_GRAY)}
    if highlight is not None:
        strong = alt.value(highlight_color(background == "dark"))
        color["color"] = alt.condition(f"datum.{_FOCUS}", strong, alt.value(CONTEXT_GRAY))

    step = BAR_WIDTH + BAR_GAP
    fill = highlight_color(background == "dark")
    grid = {"grid": True, "gridColor": CONTEXT_GRAY, "gridOpacity": GRID_OPACITY}

    def length(axis: dict[str, Any] | None) -> dict[str, Any]:
        """The encoding of a bar's length, from zero, read on ``axis``."""
        return {
            across: {
                "field": value,
                "type": "quantitative",
                "scale": {"zero": True},
                "axis": axis,
            }
        }

    def bar_panel(rows: pd.DataFrame, last: bool, name: Any = None) -> alt.LayerChart:
        """A bar chart of ``rows``, its numbers labelled only if ``last``; one of several is
        named ``name`` beside its first bar (half a band down: gestalt's own)."""
        numbers = grid | {"labels": last, "title": value if last else None}
        place = _place(data[named], horizontal, order, band, ink, last)
        if name is not None:
            place["axis"] |= named_at_left(name, ink, step / 2)
        drawn = (
            alt.Chart(rows).mark_bar(color=fill).encode(**length(numbers), **{down: place}, **color)
        )
        height = alt.Step(step) if horizontal else HEIGHT
        chart: alt.LayerChart = alt.layer(drawn, zero).properties(width="container", height=height)
        return chart

    def sparkbar_row(rows: pd.DataFrame, first: bool, last: bool, name: Any) -> alt.LayerChart:
        """One series of bars over time as a ``ROW_HEIGHT`` row, as a sparkline is drawn: named
        at its left, its numbers on the zero rule's axis at the right of the ``first`` row, the
        time axis under the ``last``. A row this short carries no gridlines."""
        hidden = {"labels": False, "ticks": False, "domain": False}
        name_axis = named_at_left(name, ink, ROW_HEIGHT / 2) | hidden
        place = _place(data[named], horizontal, order, band, ink, last)
        if not last:
            place["axis"] = None
        drawn = alt.Chart(rows).mark_bar(color=fill).encode(**length(name_axis), x=place, **color)
        rule = zero.encode(y=alt.YDatum(0, axis=ends_at_right(first)))
        row = alt.layer(drawn, rule).resolve_axis(y="independent")
        chart: alt.LayerChart = row.properties(width="container", height=ROW_HEIGHT)
        return chart

    if series is None:
        chart = bar_panel(data, last=True)
        return verified(finished(chart, title), "bars() draws only bar charts that pass check()")
    groups = categories(data[series])
    last = len(groups) - 1
    subsets = [(i, group, data[data[series] == group]) for i, group in enumerate(groups)]
    if horizontal:
        multiples = stacked([bar_panel(rows, i == last, group) for i, group, rows in subsets])
    else:
        rows_drawn = [sparkbar_row(rows, i == 0, i == last, group) for i, group, rows in subsets]
        multiples = stacked(rows_drawn, spacing=ROW_GAP)
    return verified(
        finished(multiples, title),
        "bars() draws only small multiples that pass check()",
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
