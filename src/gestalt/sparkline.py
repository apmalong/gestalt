"""Sparklines: word-sized lines with no axes (Tufte, *Beautiful Evidence*, 2006)."""

from collections.abc import Sequence
from typing import Any, Literal

import altair as alt
from altair.utils import parse_shorthand

from gestalt.palettes import CONTEXT_GRAY, highlight
from gestalt.theme import INK, SPACING, active_background

WIDTH = 100
"""Width of one sparkline, in px. Tufte, *Beautiful Evidence* (2006), "Sparklines": a sparkline
is word-sized, about as long as a word or two of the text around it."""
HEIGHT = 20
"""Height of one sparkline, in px: about the height of a line of text (Tufte, *Beautiful
Evidence*, 2006)."""
LINE_WIDTH = 1
"""Width of the line, in px: thin, so the shape reads as data rather than as a rule (Tufte,
*Beautiful Evidence*, 2006)."""
POINT_SIZE = 12
"""Area of the marked points, in px²: small dots, as on the sparklines in Tufte, *Beautiful
Evidence* (2006)."""
LABEL_GAP = SPACING[0]
"""Space between a line and its labels, in px: the value after its last point and the name before
it. The smallest step of the Spacing scale, so each reads as part of the line (Tufte, *Beautiful
Evidence*, 2006: the value sits right after the line)."""
ROW_GAP = SPACING[1]
"""Space between two sparklines, in px: the step above LABEL_GAP, so each name groups with its
own line rather than the next (proximity: Kubovy, Holcombe & Wagemans, 1998, via Wagemans et
al., 2012; ADR 0004), and still tight enough that a column of them reads as one table of small
multiples (Tufte, *Envisioning Information*, 1990)."""

SparklineMark = Literal["last", "min", "max"]

# Each mark: the row it dots (a Vega expression over the fields added below) and whether it is
# drawn in the highlight. Listed in drawing order, so the last point sits on top.
_MARKS: dict[SparklineMark, tuple[str, bool]] = {
    "min": ("datum.gestalt_rank === datum.gestalt_min.gestalt_rank", False),
    "max": ("datum.gestalt_rank === datum.gestalt_max.gestalt_rank", False),
    "last": ("datum.gestalt_rank === datum.gestalt_count", True),
}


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
    graphics. The line is 1px in context gray. ``marks`` picks points to dot, one each: the last
    value in the highlight (Tufte dots it in red), and the lowest and highest in ink.
    ``label=True`` writes the last value, in ink, to the right of the line.

    With ``by``, draws one sparkline per value of that field, named at the left in ink, in the
    order the values first appear. The rows share the x scale; each has its own y scale, since a
    sparkline shows the shape of its series, not its size against the others. The result is then
    a facet chart; without ``by`` it is a layer chart.

    ``x`` and ``y`` are field names, optionally with an Altair type (``"date:T"``).
    """
    unknown = [m for m in marks if m not in _MARKS]
    if unknown:
        raise ValueError(
            f"sparkline() marks are {', '.join(_MARKS)}; got {', '.join(map(str, unknown))}."
        )
    background = active_background()
    ink = INK[background]
    x_field, y_field = parse_shorthand(x)["field"], parse_shorthand(y)["field"]
    series = [by] if by else []  # each series is ranked and measured on its own

    base = alt.Chart().encode(
        x=alt.X(x, axis=None), y=alt.Y(y, axis=None, scale=alt.Scale(zero=False))
    )
    line = base.mark_line(color=CONTEXT_GRAY, strokeWidth=LINE_WIDTH)
    # Rank each series' rows in x order, the order the line is drawn in, so "last" works for
    # named x values too; argmin and argmax pick one row each when values tie.
    ranked = base.transform_window(
        gestalt_rank="row_number()", sort=[alt.SortField(x_field)], groupby=series
    ).transform_joinaggregate(
        gestalt_count="count()",
        gestalt_min=f"argmin({y_field})",
        gestalt_max=f"argmax({y_field})",
        groupby=list[str | alt.FieldName](series),
    )
    highlighted = highlight(background == "dark")
    layers: list[alt.Chart] = [line]
    for name, (where, in_highlight) in _MARKS.items():
        if name in marks:
            color = highlighted if in_highlight else ink
            layers.append(
                ranked.transform_filter(where).mark_point(
                    filled=True, size=POINT_SIZE, opacity=1, color=color
                )
            )
    if label:
        layers.append(
            ranked.transform_filter(_MARKS["last"][0])
            .mark_text(align="left", baseline="middle", dx=LABEL_GAP, color=ink)
            .encode(text=alt.Text(y))
        )
    single: alt.LayerChart = alt.layer(*layers, data=data).properties(width=WIDTH, height=HEIGHT)
    if by is None:
        return single
    header = alt.Header(
        title=None, labelAngle=0, labelAlign="left", labelColor=ink, labelPadding=LABEL_GAP
    )
    # Rows keep the order in which their series first appear: a facet would sort them by name.
    first_seen = alt.EncodingSortField("gestalt_row", op="min")
    faceted: alt.FacetChart = (
        single.facet(row=alt.Row(f"{by}:N", header=header, sort=first_seen), spacing=ROW_GAP)
        .transform_window(gestalt_row="row_number()")
        .resolve_scale(y="independent")
    )
    return faceted
