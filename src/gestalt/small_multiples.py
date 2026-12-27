"""Small multiples: one compact row per series, on shared scales (Tufte; ADR 0007)."""

from collections.abc import Iterable
from typing import Any

import altair as alt
import pandas as pd

from gestalt.label import LAST
from gestalt.theme import SPACING, active_look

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

PANEL_HEIGHT = 150
"""The plot's height in px of a Panel that keeps its axes and title, as in ``scatter`` and
``histogram``: half of ``form.HEIGHT``, so a few stack within a screen. gestalt's own choice."""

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
            **named_at_left(name, active_look().ink, ROW_HEIGHT / 2),
            labels=False,
            ticks=False,
            domain=False,
        )
        number_axis = y.axis(**ends_at_right(first))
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
    return stacked(charts, spacing=ROW_GAP)


def named_at_left(name: Any, ink: str, middle: float) -> dict[str, Any]:
    """Axis settings that write ``name`` as the title of a panel's left axis.

    The title is level, in ink, right-aligned against the panel and centred ``middle`` px from its
    top, as the sparkline tables of Tufte's *Beautiful Evidence* (2006) name their rows.
    """
    return {
        "title": str(name),
        "titleAngle": 0,
        "titleAlign": "right",
        "titleBaseline": "middle",
        "titleY": middle,
        "titleColor": ink,
        "titleFontWeight": "normal",
    }


def ends_at_right(first: bool) -> dict[str, Any]:
    """Axis settings for a row's numbers at its right.

    There are two, the axis' ends (gestalt's own choice), shown on the ``first`` row only, since one
    axis serves rows on a shared scale (Tufte, *Envisioning Information*, 1990). The others keep the
    room, so the plots line up.
    """
    return {
        "title": None,
        "orient": "right",
        "tickCount": 2,
        "labelOpacity": 1 if first else 0,
        "domain": False,
    }


def stacked(panels: list[alt.LayerChart], spacing: int = SPACING[2]) -> alt.VConcatChart:
    """``panels`` one above another on shared scales, ``spacing`` px apart.

    The spacing is by default a Group step, wider than the spacing inside a panel, so each reads as
    its own Group (proximity: ADR 0004). The Form that finishes it fits the whole to the container's
    width, names and axes included (``form.finished``): Vega-Lite would otherwise give each plot the
    whole width and hang the names outside it, and gives side-by-side panels the whole width each
    (ADR 0008, 0013).
    """
    chart: alt.VConcatChart = alt.vconcat(*panels, spacing=spacing).resolve_scale(
        x="shared", y="shared"
    )
    return chart


def titled(panels: Iterable[tuple[Any, alt.LayerChart]]) -> alt.VConcatChart:
    """``panels`` ``stacked``, each titled in ink with the name of the series it draws."""
    ink = active_look().ink
    return stacked(
        [
            panel.properties(title=alt.TitleParams(str(name), anchor="start", color=ink))
            for name, panel in panels
        ]
    )


def _dots(data: pd.DataFrame, y: str) -> pd.DataFrame:
    """The lowest and highest points in ink, then the last in the Highlight, drawn on top."""
    look = active_look()
    drawn = data.dropna(subset=[y])
    lowest, highest = drawn.loc[[drawn[y].idxmin()]], drawn.loc[[drawn[y].idxmax()]]
    return pd.concat(
        [
            lowest.assign(**{_DOT_FILL: look.ink}),
            highest.assign(**{_DOT_FILL: look.ink}),
            drawn[drawn[LAST]].assign(**{_DOT_FILL: look.highlight}),
        ]
    )
