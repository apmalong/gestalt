"""The slope Form: Tufte's slopegraph, series compared between two points, named at both ends."""

import json
from collections.abc import Sequence
from typing import Any, Literal

import altair as alt
import pandas as pd

from gestalt.errors import GestaltError
from gestalt.fields import (
    Value,
    categories,
    dates_as_names,
    drawn_columns,
    field_type,
    highlighted,
    require_numbers,
    require_one_row_per,
    require_series_values,
)
from gestalt.form import HEIGHT, finished, too_many_colors, verified
from gestalt.label import LABEL_GAP, nudge, readable, shift
from gestalt.palettes import BACKGROUND_COLORS, CONTEXT_GRAY, categorical
from gestalt.series import focus_layers
from gestalt.theme import INK, SPACING, active_background

_POINT = "gestalt_point"
"""The data column naming each row's point, as the headings write it."""
_LEFT, _RIGHT = "gestalt_left", "gestalt_right"
"""The data columns holding each series' name at the left end ("East 112") and the right
("131 East")."""

LEADER_RUN = SPACING[2]
"""How far names sit beside their points when an end needs leaders, in px: a step up the
Spacing scale, so each leader slants enough to be read as one line (gestalt's own)."""


def slope(
    data: pd.DataFrame,
    x: str,
    y: str,
    *,
    series: str,
    highlight: Value | Sequence[Value] | None = None,
    title: str | None = None,
) -> alt.LayerChart:
    """A slopegraph of ``y`` for each ``series`` between the two points ``x`` holds.

    Tufte, *Beautiful Evidence* (2006): each series is one line between two columns, named with
    its value at both ends, "East 112" at the left and "131 East" at the right, so the reader
    reads the names, the numbers and the slopes at once and needs no axis, gridline or legend.
    The two points head their columns above the plot, as Tufte's do (gestalt's own: drawn as a
    top axis without its line or ticks). Numbers take thousands separators and the decimals the
    data uses, no more (gestalt's own). End labels that would collide move apart, as ``lines``
    moves its own (``label.nudge``); then every name at that end is tied to its point by a
    leader (``_leaders``). ``x`` holds exactly two points: dates and numbers in their
    order, a categorical in its own, anything else as the data gives them; more is refused in
    favour of ``lines()``. Each series has one row at each point.

    Every line and name is drawn in ink, as Tufte draws them, so any number of series may be
    compared. ``highlight`` names the series in Focus: they take the categorical colors, the
    Highlight first, drawn heavier and on top, and the rest go Context gray and thinner,
    underneath, as in ``lines`` (Few, *Now You See It*, 2009; ADR 0003). A Focus of more series
    than colors is refused. The plot fills the container's width and is ``form.HEIGHT`` px
    tall. The chart carries the gestalt theme for the background ``use_theme()`` chose.

    A series column holding missing values is refused, since a series is named by its value: a
    date by its day, and its time unless that is midnight.
    """
    data = drawn_columns("slope", data, [x, y, series])
    require_series_values("slope", data, series)
    data, highlight = dates_as_names(data, series, highlight, [x, y])
    points = _points(data[x])
    if len(points) != 2:
        raise GestaltError(f"slope() compares two points: {x!r} holds {len(points)}; use lines().")
    require_one_row_per("slope", data, [x, series])
    require_numbers("slope", data, [y])
    names = categories(data[series])
    _require_both_points(data, x, y, series, names, points)
    background = active_background()
    ink, paper = INK[background], BACKGROUND_COLORS[background]
    focus = None if highlight is None else highlighted("slope", highlight, names, series)
    if focus is not None and (refusal := too_many_colors("slope", focus, highlighted=True)):
        raise GestaltError(refusal)

    headings = [_heading(point) for point in points]
    shown = data.assign(
        **{
            _POINT: data[x].map(dict(zip(points, headings, strict=True))),
            _LEFT: data[series].astype(str) + " " + _numbers(data[y]),
            _RIGHT: _numbers(data[y]) + " " + data[series].astype(str),
        }
    )
    position: dict[str, Any] = {
        "x": {
            "field": _POINT,
            "type": "ordinal",
            "sort": headings,
            "scale": {"type": "point", "padding": 0},
            "axis": {
                "orient": "top",
                "domain": False,
                "ticks": False,
                "grid": False,
                "labelAngle": 0,
                "labelColor": ink,
                "labelPadding": SPACING[1],
                "title": None,
            },
        },
        # Padding so the names at the highest and lowest points fit without moving.
        "y": {
            "field": y,
            "type": "quantitative",
            "scale": {"zero": False, "nice": False, "padding": SPACING[1]},
            "axis": None,
        },
    }
    base = alt.Chart(shown).encode(**position, detail=alt.Detail(series, type="nominal"))
    if focus is None:
        drawn = [base.mark_line(color=ink)]
        colors = dict.fromkeys(names, ink)
    else:
        palette = dict(zip(focus, categorical(background == "dark").colors, strict=False))
        context, focus_layer = focus_layers(base, focus, series)
        focus_layer = focus_layer.encode(
            color=alt.Color(
                series,
                type="nominal",
                scale=alt.Scale(domain=focus, range=list(palette.values())),
                legend=None,
            )
        )
        drawn = [context, focus_layer]
        colors = {name: palette.get(name, CONTEXT_GRAY) for name in names}
    color = {
        "field": series,
        "type": "nominal",
        "scale": {"domain": names, "range": [readable(c, paper) for c in colors.values()]},
        "legend": None,
    }
    ends, leaders = [], []
    ends_at: list[tuple[str, str, Literal["left", "right"], float]] = [
        (headings[0], _LEFT, "right", -LABEL_GAP),
        (headings[1], _RIGHT, "left", LABEL_GAP),
    ]
    for point, text, align, dx in ends_at:
        end = base.transform_filter(f"datum[{json.dumps(_POINT)}] == {json.dumps(point)}")
        end.mark = alt.MarkDef(type="text", align=align, baseline="middle", dx=dx)
        end.encoding = alt.FacetedEncoding.from_dict(
            {**position, "text": {"field": text, "type": "nominal"}, "color": color}
        )
        moved = nudge(end, drawn, series)
        ends.append(end)
        if any(moved.values()):
            # Room for the leaders to slant, so each reads as tying one name to one point.
            end.mark.dx = LEADER_RUN if dx > 0 else -LEADER_RUN
            leaders.append(_leaders(end, moved, series, end.mark.dx, y))
    chart: alt.LayerChart = (
        alt.layer(*drawn, *leaders, *ends)
        .resolve_scale(color="independent")
        .properties(width="container", height=HEIGHT)
    )
    return verified(
        finished(chart, title, "slope"),
        "slope() names each series at both ends, but these names cannot all be placed legibly",
    )


def _leaders(
    names: alt.Chart, moved: dict[str, float], series: str, dx: float, y: str
) -> alt.Chart:
    """A thin line from each point at this end to its name, in the name's color, so every name
    touches what it names. Imhof, "Positioning names on maps" (1975): a name that cannot sit
    beside its feature is tied to it by a leader. Every name at the end takes one, not only the
    ``moved``: a name left in place beside a moved neighbour's point, or one sharing its value,
    is as near that point as its own (gestalt's own)."""
    offset = shift(moved, series)
    leader = names.copy()
    leader.mark = alt.MarkDef(type="rule", strokeWidth=1, x2Offset=dx, y2Offset=alt.ExprRef(offset))
    encoding = names.encoding.to_dict()
    leader.encoding = alt.FacetedEncoding.from_dict(
        {
            "x": encoding["x"],
            "y": encoding["y"],
            "x2": {"field": encoding["x"]["field"]},
            "y2": {"field": y},
            "color": encoding["color"],
        }
    )
    return leader


def _points(column: pd.Series) -> list[Any]:
    """The points ``x`` holds, left to right: a categorical's in its own order, dates and numbers
    sorted, anything else as the data gives them. Categories the data does not use are no
    points."""
    found = list(column.dropna().drop_duplicates())
    if isinstance(column.dtype, pd.CategoricalDtype):
        return [point for point in categories(column) if point in found]
    return sorted(found) if field_type(column) != "nominal" else found


def _heading(point: Any) -> str:
    """A point as its column's heading: a whole number without decimals, a date at the start of
    a year as the year, any other date as the day (gestalt's own: the shortest heading that
    still names the point)."""
    if isinstance(point, pd.Timestamp):
        return str(point.year) if (point.month, point.day) == (1, 1) else point.strftime("%Y-%m-%d")
    if isinstance(point, float) and point.is_integer():
        return str(int(point))
    return str(point)


def _numbers(values: pd.Series) -> pd.Series:
    """Each value with thousands separators and the fewest decimals that write every value of
    the column exactly, trailing zeros dropped: 1,250, 3.5 and 12.75 (gestalt's own: every digit
    the data holds, and none it does not)."""
    decimals = next(
        (d for d in range(7) if all(abs(v * 10**d - round(v * 10**d)) < 1e-6 for v in values)),
        6,
    )

    def written(value: float) -> str:
        text = f"{value:,.{decimals}f}"
        return text.rstrip("0").rstrip(".") if "." in text else text

    return values.map(written)


def _require_both_points(
    data: pd.DataFrame, x: str, y: str, series: str, names: list[Any], points: list[Any]
) -> None:
    """Refuse a series without a value at one of the two points."""
    present = data[data[y].notna()]
    for name in names:
        held = set(present[present[series] == name][x])
        missing = [point for point in points if point not in held]
        if missing:
            raise GestaltError(
                f"slope() draws each series at both points: {name} has no value at "
                f"{_heading(missing[0])}; drop it from the data."
            )
