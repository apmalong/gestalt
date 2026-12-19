"""The slope Form: Tufte's slopegraph, series compared between two points, named at both ends."""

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
from gestalt.form import finished, too_many_colors, verified
from gestalt.label import LABEL_GAP, nudge, readable
from gestalt.lines import CONTEXT_STROKE, FOCUS_STROKE, HEIGHT
from gestalt.palettes import BACKGROUND_COLORS, CONTEXT_GRAY, categorical
from gestalt.theme import INK, SPACING, active_background

_POINT = "gestalt_point"
"""The data column naming each row's point, as the headings write it."""
_LEFT, _RIGHT = "gestalt_left", "gestalt_right"
"""The data columns holding each series' name at the left end ("East 112") and the right
("131 East")."""


def slope(
    data: pd.DataFrame,
    x: str,
    y: str,
    series: str,
    highlight: Value | Sequence[Value] | None = None,
    title: str | None = None,
) -> alt.LayerChart:
    """A slopegraph of ``y`` for each ``series`` between the two points ``x`` holds.

    Tufte, *Beautiful Evidence* (2006): each series is one line between two columns, named with
    its value at both ends, "East 112" at the left and "131 East" at the right, so the reader
    reads the names, the numbers and the slopes at once and needs no axis, gridline or legend.
    The two points head their columns above the plot. Numbers take thousands separators and the
    decimals the data uses, no more. Names that would collide move apart, as ``lines`` moves its
    end names (``label.nudge``). ``x`` holds exactly two points: dates and numbers in their
    order, a categorical in its own, anything else as the data gives them; more is refused in
    favour of ``lines()``. Each series has one row at each point.

    Every line and name is drawn in ink, as Tufte draws them, so any number of series may be
    compared. ``highlight`` names the series in Focus: they take the categorical colors, the
    Highlight first, drawn heavier and on top, and the rest go Context gray and thinner,
    underneath, as in ``lines`` (Few, *Now You See It*, 2009; ADR 0003). A Focus of more series
    than colors is refused. The plot fills the container's width and is ``lines.HEIGHT`` px
    tall. The chart carries the gestalt theme for the background ``use_theme()`` chose.
    """
    require_columns("slope", data, [x, y, series])
    points = _points(data[x])
    if len(points) != 2:
        raise ValueError(f"slope() compares two points: {x!r} holds {len(points)}; use lines().")
    require_one_row_per("slope", data, [x, series])
    require_numbers("slope", data, [y])
    names = categories(data[series])
    _require_both_points(data, x, y, series, names, points)
    background = active_background()
    ink, paper = INK[background], BACKGROUND_COLORS[background]
    focus = None if highlight is None else highlighted("slope", highlight, names, series)
    if focus is not None and (refusal := too_many_colors("slope", focus, highlighted=True)):
        raise ValueError(refusal)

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
        "y": {"field": y, "type": "quantitative", "scale": {"zero": False}, "axis": None},
    }
    base = alt.Chart(shown).encode(**position, detail=alt.Detail(series, type="nominal"))
    if focus is None:
        drawn = [base.mark_line(color=ink)]
        colors = dict.fromkeys(names, ink)
    else:
        in_focus = f"indexof({json.dumps(focus)}, datum[{json.dumps(series)}]) >= 0"
        palette = dict(zip(focus, categorical(background == "dark").colors, strict=False))
        context = (
            base.mark_line(strokeWidth=CONTEXT_STROKE, color=CONTEXT_GRAY)
            .encode(color=alt.value(CONTEXT_GRAY))
            .transform_filter(f"!({in_focus})")
        )
        strong = (
            base.mark_line(strokeWidth=FOCUS_STROKE)
            .encode(
                color=alt.Color(
                    series,
                    type="nominal",
                    scale=alt.Scale(domain=focus, range=list(palette.values())),
                    legend=None,
                )
            )
            .transform_filter(in_focus)
        )
        drawn = [context, strong]
        colors = {name: palette.get(name, CONTEXT_GRAY) for name in names}
    color = {
        "field": series,
        "type": "nominal",
        "scale": {"domain": names, "range": [readable(c, paper) for c in colors.values()]},
        "legend": None,
    }
    ends = []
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
        nudge(end, drawn, series)
        ends.append(end)
    chart: alt.LayerChart = (
        alt.layer(*drawn, *ends)
        .resolve_scale(color="independent")
        .properties(width="container", height=HEIGHT)
    )
    return verified(
        finished(chart, title),
        "slope() names each series at both ends, but these names cannot all be placed legibly",
    )


def _points(column: pd.Series) -> list[Any]:
    """The points ``x`` holds, left to right: a categorical's in its own order, dates and numbers
    sorted, anything else as the data gives them."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        return categories(column)
    found = list(column.dropna().drop_duplicates())
    return sorted(found) if field_type(column) != "nominal" else found


def _heading(point: Any) -> str:
    """A point as its column's heading: a whole number without decimals, a date at the start of
    a year as the year, any other date as the day."""
    if isinstance(point, pd.Timestamp):
        return str(point.year) if (point.month, point.day) == (1, 1) else point.strftime("%Y-%m-%d")
    if isinstance(point, float) and point.is_integer():
        return str(int(point))
    return str(point)


def _numbers(values: pd.Series) -> pd.Series:
    """Each value with thousands separators and the fewest decimals that write every value of
    the column exactly, trailing zeros dropped: 1,250, 3.5 and 12.75."""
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
            raise ValueError(
                f"slope() draws each series at both points: {name} has no value at "
                f"{_heading(missing[0])}; drop it from the data."
            )
