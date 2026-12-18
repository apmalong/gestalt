"""Small multiples: one compact row per series, on shared scales (Tufte; ADR 0007)."""

from typing import Any

import altair as alt
import pandas as pd

from gestalt.label import LAST
from gestalt.palettes import highlight
from gestalt.theme import INK, SPACING, active_background

ROW_HEIGHT = 24
"""Height of a row's plot, in px: the smallest at which a reader still estimates a line's values
well, per Heer, Kong & Agrawala, "Sizing the horizon" (2009); also about a line of text, as Tufte
sizes a sparkline (*Beautiful Evidence*, 2006)."""
ROW_GAP = SPACING[1]
"""Space between two rows, in px: the step above the 4px inside a row, so each name groups with
its own line rather than the next (proximity: Kubovy, Holcombe & Wagemans, 1998, via Wagemans et
al., 2012; ADR 0004)."""
LINE_WIDTH = 1
"""Width of a row's line, in px: thin, so the shape reads as data rather than as a rule (Tufte,
*Beautiful Evidence*, 2006)."""
DOT_SIZE = 12
"""Area of the dots, in px²: small, as on the sparklines in Tufte, *Beautiful Evidence* (2006)."""

_DOT_FILL = "gestalt_dot_fill"
"""The data column holding each dot's color."""


def rows(
    frame: pd.DataFrame,
    x: alt.X,
    y: alt.Y,
    y_field: str,
    series: str | None,
    line_colors: dict[Any, str],
) -> alt.VConcatChart:
    """One row per series, in the order of ``line_colors``, each line in its color there.

    Tufte, *Envisioning Information* (1990): small multiples on shared scales, so the rows compare
    by position; one axis serves them all, so only the first row shows its numbers and only the
    last its x axis. Each row is named at its left, and its numbers stand at the right, as in the
    sparkline tables of Tufte's *Beautiful Evidence* (2006), so a name never reads as a number.
    Its last value is dotted in the Highlight and its lowest and highest in ink, as on Tufte's
    sparklines. Each row draws its name as the title of a left y axis and its numbers on a right
    one, hidden but on the first row, so every row takes the same room and the plots line up
    (gestalt's own); two numbers, the axis' ends, are gestalt's own choice too.
    ``frame`` marks each line's last point in the ``LAST`` column.
    """
    names = list(line_colors)
    charts = []
    for i, name in enumerate(names):
        data = frame if series is None else frame[frame[series] == name]
        first, bottom = i == 0, i == len(names) - 1
        # The line's y axis, at the left, carries the name; the dots', at the right, the numbers.
        name_axis = y.axis(
            title=str(name),
            titleAngle=0,
            titleAlign="right",
            titleBaseline="middle",
            titleY=ROW_HEIGHT / 2,
            titleColor=INK[active_background()],
            titleFontWeight="normal",
            labels=False,
            ticks=False,
            domain=False,
        )
        number_axis = y.axis(
            title=None, orient="right", tickCount=2, labelOpacity=1 if first else 0, domain=False
        )
        row_x = x.axis(title=None) if bottom else x.axis(None)
        line = (
            alt.Chart(data)
            .mark_line(color=line_colors[name], strokeWidth=LINE_WIDTH)
            .encode(x=row_x, y=name_axis)
        )
        marked = alt.Chart(_dots(data, y_field)).mark_point(filled=True, size=DOT_SIZE, opacity=1)
        dots = marked.encode(
            x=row_x, y=number_axis, color=alt.Color(_DOT_FILL, type="nominal", scale=None)
        )
        row = alt.layer(line, dots).resolve_axis(y="independent")
        charts.append(row.properties(width="container", height=ROW_HEIGHT))
    # The rows, names and axes included, fit the container's width: by default Vega would give
    # each plot the whole width and hang the names outside it.
    stacked: alt.VConcatChart = (
        alt.vconcat(*charts, spacing=ROW_GAP)
        .resolve_scale(x="shared", y="shared")
        .properties(autosize=alt.AutoSizeParams(type="fit-x", contains="padding"))
    )
    return stacked


def stacked(panels: list[alt.LayerChart]) -> alt.VConcatChart:
    """``panels``, each already titled with its series, one above another on shared scales.
    Each fills the container's width, names and axes included: Vega-Lite would give side-by-side
    panels the whole width each (ADR 0008). A Group step apart, so each title groups with its own
    panel (proximity: ADR 0004)."""
    chart: alt.VConcatChart = (
        alt.vconcat(*panels, spacing=SPACING[2])
        .resolve_scale(x="shared", y="shared")
        .properties(autosize=alt.AutoSizeParams(type="fit-x", contains="padding"))
    )
    return chart


def _dots(data: pd.DataFrame, y: str) -> pd.DataFrame:
    """The lowest and highest points in ink, then the last in the Highlight, drawn on top."""
    background = active_background()
    drawn = data.dropna(subset=[y])
    lowest, highest = drawn.loc[[drawn[y].idxmin()]], drawn.loc[[drawn[y].idxmax()]]
    ink = INK[background]
    return pd.concat(
        [
            lowest.assign(**{_DOT_FILL: ink}),
            highest.assign(**{_DOT_FILL: ink}),
            drawn[drawn[LAST]].assign(**{_DOT_FILL: highlight(background == "dark")}),
        ]
    )
