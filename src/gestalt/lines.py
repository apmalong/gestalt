"""The lines Form: change over time, each line named where it ends (Tufte, Few, Wilke)."""

from typing import Any

import altair as alt
import pandas as pd
from pandas.api import types

from gestalt.form import verified
from gestalt.label import named
from gestalt.palettes import categorical
from gestalt.theme import active_background, themed

HEIGHT = 300
"""The plot's height in px; its width fills the container."""

_NAMES_DO_NOT_FIT = "The names of these lines cannot all be placed legibly at their ends."
_LEGEND_INSTEAD = "gestalt drew a legend instead, in the order the lines end."


def lines(
    data: pd.DataFrame, x: str, y: str, series: str | None = None, title: str | None = None
) -> alt.Chart | alt.LayerChart:
    """A line chart of ``y`` over ``x``, one line per value of ``series``, each named at its end.

    Field types come from the columns: dates are temporal, numbers quantitative, and anything else
    an ordered category, in the order the data gives (or a categorical column's own order). Each
    row is one point: data with two rows for one ``x`` (and ``series``) is refused, so aggregate
    it first. Each series takes the next categorical color in the order the lines end, top to
    bottom, so the colors stay put when the data is filtered from below.

    Each line is named at its right end, in place of a legend (Wilke, *Fundamentals of Data
    Visualization*, 2019, ch. 20), and the chart is checked at a phone's and a desktop's width.
    When the names cannot all be placed legibly, it is drawn with a legend instead, in the order
    the lines end (Huestegge & Philipp, 2011), and a ``FallbackWarning`` says so (ADR 0006).
    More series than the categorical palette has colors are refused: the reader could not tell
    them apart. The chart carries the gestalt theme for the background ``use_theme()`` chose.
    """
    _require_columns(data, [x, y] if series is None else [x, y, series])
    keys = [x] if series is None else [x, series]
    repeats = int(data.duplicated(keys).sum())
    if repeats:
        raise ValueError(
            f"lines() draws one point per {' and '.join(keys)}, but {repeats} rows repeat one: "
            "aggregate first."
        )
    chart: alt.Chart = (
        alt.Chart(data)
        .mark_line()
        .encode(x=_position(alt.X, data[x]), y=_position(alt.Y, data[y]))
        .properties(width="container", height=HEIGHT)
    )
    if title is not None:
        chart = chart.properties(title=title)
    if series is None:
        return verified(themed(chart), "This line chart does not pass check().")
    order = _ends_top_to_bottom(data, x, y, series)
    background = active_background()
    palette = categorical(background == "dark").colors
    if len(order) > len(palette):
        raise ValueError(
            f"{len(order)} series: a line chart on a {background} background can tell at most "
            f"{len(palette)} apart by color."
        )
    colors = dict(zip(order, palette, strict=False))
    scale = alt.Scale(domain=order, range=list(colors.values()))
    with_legend = chart.encode(color=alt.Color(series, type="nominal", scale=scale))
    return verified(
        named(with_legend, series, colors),
        _NAMES_DO_NOT_FIT,
        fallback=themed(with_legend),
        instead=_LEGEND_INSTEAD,
    )


def _require_columns(data: pd.DataFrame, fields: list[str]) -> None:
    for field in fields:
        if field not in data.columns:
            columns = ", ".join(map(str, data.columns))
            raise ValueError(f"The data has no column {field!r}; its columns are {columns}.")


def _position(channel: type[alt.X] | type[alt.Y], column: pd.Series) -> Any:
    """The encoding of ``column`` on x or y, typed from its dtype."""
    name = str(column.name)
    if types.is_datetime64_any_dtype(column):
        return channel(name, type="temporal")
    if types.is_numeric_dtype(column) and not types.is_bool_dtype(column):
        # The scale spans the data, not zero: a line's message is its slope, which a zero
        # baseline flattens; only bars, whose message is length, must start at zero (Few, *Show
        # Me the Numbers*, 2nd ed., 2012). A numeric x, such as a year, never starts at zero.
        return channel(name, type="quantitative", scale=alt.Scale(zero=False))
    return channel(name, type="ordinal", sort=_categories(column))


def _categories(column: pd.Series) -> list[Any]:
    """A category column's values in order: a categorical's own, else as the data gives them."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        return list(column.cat.categories)
    return list(column.drop_duplicates())


def _ends_top_to_bottom(data: pd.DataFrame, x: str, y: str, series: str) -> list[Any]:
    """The series in the order their lines end, from the highest last point to the lowest."""
    drawn = data.dropna(subset=[y])
    at = drawn[x]
    if not (types.is_datetime64_any_dtype(at) or types.is_numeric_dtype(at)):
        at = at.map({value: i for i, value in enumerate(_categories(data[x]))})
    last = drawn.assign(_at=at).sort_values("_at", kind="stable").groupby(series, sort=False).last()
    return list(last[y].sort_values(ascending=False, kind="stable").index)
