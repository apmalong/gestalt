"""Sparklines: word-sized lines with no axes (Tufte, *Beautiful Evidence*, 2006)."""

import json
from collections.abc import Sequence
from typing import Any, Literal

import altair as alt

from gestalt.palettes import CONTEXT_GRAY, highlight
from gestalt.theme import INK, active_background

WIDTH = 100
"""Width of one sparkline, in px. Tufte, *Beautiful Evidence* (2006): a sparkline is word-sized,
about as long as a word or two of the text around it."""
HEIGHT = 20
"""Height of one sparkline, in px: about the height of a line of text (Tufte, 2006)."""
LINE_WIDTH = 1
"""Width of the line, in px: thin, so the shape reads as data rather than as a rule (Tufte)."""
POINT_SIZE = 12
"""Area of the marked points, in px²: small dots, as on Tufte's sparklines."""
ROW_GAP = 4
"""Space between two sparklines, in px."""

SparklineMark = Literal["last", "min", "max"]
MARKS: tuple[SparklineMark, ...] = ("last", "min", "max")


def sparkline(
    data: Any,
    *,
    x: str,
    y: str,
    by: str | None = None,
    marks: Sequence[SparklineMark] = ("last",),
    label: bool = False,
) -> alt.LayerChart | alt.FacetChart:
    """A word-sized line of ``y`` over ``x``, with no axes, gridlines or frame.

    Tufte, *Beautiful Evidence* (2006), "Sparklines": data-intense, design-simple, word-sized
    graphics. The line is 1px in context gray. ``marks`` picks points to mark: the last value in
    the highlight (Tufte marks it in red), and the minimum and maximum in ink. ``label=True``
    writes the last value to the right of the line.

    With ``by``, draws one sparkline per value of that field, named at the left. The rows share
    the x scale; each has its own y scale, since a sparkline shows the shape of its series,
    not its size against the others.

    ``x`` and ``y`` are field names, optionally with an Altair type (``"date:T"``).
    """
    unknown = [m for m in marks if m not in MARKS]
    if unknown:
        raise ValueError(
            f"sparkline() marks are {', '.join(MARKS)}; got {', '.join(map(str, unknown))}."
        )
    background = active_background()
    ink = INK[background]
    x_field, y_field = x.split(":")[0], y.split(":")[0]
    groupby: list[str | alt.FieldName] = [by] if by else []

    base = alt.Chart().encode(
        x=alt.X(x, axis=None), y=alt.Y(y, axis=None, scale=alt.Scale(zero=False))
    )
    line = base.mark_line(color=CONTEXT_GRAY, strokeWidth=LINE_WIDTH)
    # The last, lowest and highest rows of each series, found by comparing each row with the
    # series' extremes. "+" turns dates into numbers, which compare by value.
    extremes = base.transform_joinaggregate(
        gestalt_last=f"max({x_field})",
        gestalt_min=f"min({y_field})",
        gestalt_max=f"max({y_field})",
        groupby=groupby,
    )
    datum_x, datum_y = f"+datum[{json.dumps(x_field)}]", f"+datum[{json.dumps(y_field)}]"
    where = {
        "last": f"{datum_x} === +datum.gestalt_last",
        "min": f"{datum_y} === +datum.gestalt_min",
        "max": f"{datum_y} === +datum.gestalt_max",
    }
    # Min and max first, so the last point is drawn over them where they coincide.
    ordered = sorted(set(marks), key=lambda m: m == "last")
    points = [
        extremes.transform_filter(where[m]).mark_point(
            filled=True,
            size=POINT_SIZE,
            opacity=1,
            color=highlight(background == "dark") if m == "last" else ink,
        )
        for m in ordered
    ]
    layers = [line, *points]
    if label:
        layers.append(
            extremes.transform_filter(where["last"])
            .mark_text(align="left", baseline="middle", dx=4, color=ink)
            .encode(text=alt.Text(y))
        )
    one = alt.layer(*layers, data=data).properties(width=WIDTH, height=HEIGHT)
    if by is None:
        return one
    header = alt.Header(title=None, labelAngle=0, labelAlign="left", labelColor=ink)
    # Rows keep the order in which their series first appear: a facet would sort them by name.
    first_seen = alt.EncodingSortField("gestalt_row", op="min")
    faceted: alt.FacetChart = (
        one.facet(row=alt.Row(f"{by}:N", header=header, sort=first_seen), spacing=ROW_GAP)
        .transform_window(gestalt_row="row_number()")
        .resolve_scale(y="independent")
    )
    return faceted
