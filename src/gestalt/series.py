"""What the Forms that tell series apart by color share: the Focus, and each series' color."""

from typing import Any

import altair as alt
import pandas as pd

from gestalt.fields import categories, field_type
from gestalt.palettes import CONTEXT_GRAY, categorical
from gestalt.palettes import highlight as highlight_color
from gestalt.theme import INK, active_background

FOCUS = "gestalt_focus"
"""The data column that marks each row in Focus."""


def in_focus(
    data: pd.DataFrame, field: str, focus: list[Any] | None
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """``data`` with the rows whose ``field`` is in ``focus`` marked and drawn last, so they sit
    on top, and the color encoding that draws them in the Highlight and the rest in Context
    gray: Few, *Now You See It* (2009). Without a Focus, the data as given and no encoding."""
    if focus is None:
        return data, {}
    marked = data.assign(**{FOCUS: data[field].isin(focus)}).sort_values(FOCUS, kind="stable")
    return marked, {"color": focus_color(marked, field, focus)}


def focus_color(data: pd.DataFrame, field: str, focus: list[Any]) -> Any:
    """The color encoding that draws the values of ``field`` in ``focus`` in the Highlight and
    the rest in Context gray: Few, *Now You See It* (2009). ``data`` marks the rows in Focus in
    its ``FOCUS`` column. Each value's color is named on a scale of ``field``, so a Dashboard
    can find it and keep it one color across its parts (ADR 0013); dates, which a scale of names
    cannot match, are drawn by the ``FOCUS`` mark instead."""
    strong = highlight_color(active_background() == "dark")
    if field_type(data[field]) == "temporal":
        return alt.condition(f"datum.{FOCUS}", alt.value(strong), alt.value(CONTEXT_GRAY))
    values = [v.item() if hasattr(v, "item") else v for v in categories(data[field])]
    return alt.Color(
        field,
        type="nominal",
        scale=alt.Scale(
            domain=values, range=[strong if v in focus else CONTEXT_GRAY for v in values]
        ),
        legend=None,
        title=None,
    )


def series_color(field: str, order: list[Any], colored: list[Any]) -> alt.Color:
    """The color of each series of ``field``: those in ``colored`` take the categorical colors
    in turn, the rest of ``order`` Context gray, and a legend above the plot names the colored
    ones in that order, so legend and marks read alike (Huestegge & Philipp, 2011)."""
    background = active_background()
    palette = dict(zip(colored, categorical(background == "dark").colors, strict=False))
    legend = alt.Legend(
        orient="top",
        direction="horizontal",
        title=None,
        values=colored,
        labelColor=INK[background],
    )
    return alt.Color(
        field,
        type="nominal",
        scale=alt.Scale(domain=order, range=[palette.get(s, CONTEXT_GRAY) for s in order]),
        legend=legend,
    )
