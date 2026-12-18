"""The lines Form: change over time, each line named where it ends (Tufte, Few, Wilke)."""

from typing import Any

import altair as alt
import pandas as pd
from pandas.api import types

from gestalt.form import verified
from gestalt.label import LAST, with_end_labels
from gestalt.palettes import categorical
from gestalt.theme import active_background, themed

HEIGHT = 300
"""The plot's height in px; its width fills the container. gestalt's own choice: tall enough for
five End labels to clear each other with room to spare, short enough to sit beside text."""


def lines(
    data: pd.DataFrame, x: str, y: str, series: str | None = None, title: str | None = None
) -> alt.Chart | alt.LayerChart:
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
    fallback legend lists the colors in palette order: gestalt's own choice. More series than the
    palette has colors are refused, since the reader could not tell them apart. The chart carries
    the gestalt theme for the background ``use_theme()`` chose.
    """
    _require_columns(data, [x, y] if series is None else [x, y, series])
    data = data.reset_index(drop=True)
    keys = [x] if series is None else [x, series]
    repeats = int(data.duplicated(keys).sum())
    if repeats:
        raise ValueError(
            f"lines() draws one point per {' and '.join(keys)}: {repeats} rows repeat one; "
            "aggregate first."
        )
    last = _last_points(data, x, y, keys[1:])
    chart: alt.Chart = (
        alt.Chart(data.assign(**{LAST: last}))
        .mark_line()
        .encode(x=_position(alt.X, data[x]), y=_position(alt.Y, data[y]))
        .properties(width="container", height=HEIGHT)
    )
    if title is not None:
        chart = chart.properties(title=title)
    if series is None:
        return verified(
            themed(chart), "lines() draws only lines that pass check(): this one fails."
        )
    ends = data[last].sort_values(y, ascending=False, kind="stable")
    order = list(ends[series])
    background = active_background()
    palette = categorical(background == "dark").colors
    if len(order) > len(palette):
        raise ValueError(
            f"lines() tells series apart by color: {len(order)} series is more than the "
            f"{len(palette)} colors of the {background} palette."
        )
    colors = dict(zip(order, palette, strict=False))
    scale = alt.Scale(domain=order, range=list(colors.values()))
    with_legend = chart.encode(color=alt.Color(series, type="nominal", scale=scale))
    return verified(
        themed(with_end_labels(with_legend, series, colors)),
        "lines() names each line at its end: these names cannot all be placed legibly.",
        fallback=themed(with_legend),
        instead="gestalt drew a legend instead, in the order the lines end.",
    )


def _require_columns(data: pd.DataFrame, fields: list[str]) -> None:
    for field in fields:
        if field not in data.columns:
            columns = ", ".join(map(str, data.columns))
            raise ValueError(
                f"lines() draws columns of the data: {field!r} is not one of {columns}."
            )


def _position(channel: type[alt.X] | type[alt.Y], column: pd.Series) -> Any:
    """The encoding of ``column`` on x or y, typed from its dtype."""
    name = str(column.name)
    if types.is_datetime64_any_dtype(column):
        return channel(name, type="temporal")
    if types.is_numeric_dtype(column) and not types.is_bool_dtype(column):
        return channel(name, type="quantitative", scale=alt.Scale(zero=False))
    return channel(name, type="nominal", sort=_categories(column))


def _categories(column: pd.Series) -> list[Any]:
    """A category column's values in order: a categorical's own, else as the data gives them."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        return list(column.cat.categories)
    return list(column.drop_duplicates())


def _last_points(data: pd.DataFrame, x: str, y: str, series: list[str]) -> Any:
    """Which rows are their line's last point: the one with a y drawn farthest right."""
    at = data[x]
    if not (types.is_datetime64_any_dtype(at) or types.is_numeric_dtype(at)):
        at = at.map({value: i for i, value in enumerate(_categories(at))})
    drawn = at[data[y].notna()]
    if not series:
        return data.index == drawn.idxmax()
    farthest = drawn.groupby(data.loc[drawn.index, series[0]]).idxmax()
    return data.index.isin(farthest)
