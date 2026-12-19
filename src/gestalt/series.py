"""What the Forms that tell series apart by color share: the Focus, and each series' color."""

from typing import Any

import altair as alt
import pandas as pd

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
    strong = alt.value(highlight_color(active_background() == "dark"))
    return marked, {"color": alt.condition(f"datum.{FOCUS}", strong, alt.value(CONTEXT_GRAY))}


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
