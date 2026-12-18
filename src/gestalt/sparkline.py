"""Sparklines: word-sized lines with no axes (Tufte, *Beautiful Evidence*, 2006)."""

import json

import altair as alt
import pandas as pd

from gestalt.fields import (
    categories,
    field_type,
    require_columns,
    require_numbers,
    require_one_row_per,
)
from gestalt.form import finished, verified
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
"""Space between a line and its name before it, in px: the smallest step of the Spacing scale,
so the name reads as part of the line (proximity: Kubovy, Holcombe & Wagemans, 1998, via
Wagemans et al., 2012; ADR 0004)."""
ROW_GAP = SPACING[1]
"""Space between two sparklines, in px: the step above LABEL_GAP, so each name groups with its
own line rather than the next (proximity: Kubovy, Holcombe & Wagemans, 1998, via Wagemans et
al., 2012; ADR 0004), and still tight enough that a column of them reads as one table of small
multiples (Tufte, *Envisioning Information*, 1990)."""

# Each dot: the row it marks (a Vega expression over the fields added below) and whether it is
# drawn in the highlight. Listed in drawing order, so the last point sits on top.
_DOTS: dict[str, tuple[str, bool]] = {
    "min": ("datum.gestalt_rank === datum.gestalt_min.gestalt_rank", False),
    "max": ("datum.gestalt_rank === datum.gestalt_max.gestalt_rank", False),
    "last": ("datum.gestalt_rank === datum.gestalt_count", True),
}


def sparkline(
    data: pd.DataFrame, x: str, y: str, by: str | None = None, title: str | None = None
) -> alt.LayerChart | alt.FacetChart:
    """A word-sized line of ``y`` over ``x``, with no axes, gridlines or frame.

    Tufte, *Beautiful Evidence* (2006), "Sparklines": data-intense, design-simple, word-sized
    graphics. The line is 1px in context gray, with three dots: the last value in the highlight
    (Tufte dots it in red), and the lowest and highest in ink, as on Tufte's own sparklines.

    With ``by``, draws one sparkline per value of that field, named at the left in ink, in the
    order the values first appear. The rows share the x scale; each has its own y scale, since a
    sparkline shows the shape of its series, not its size against the others. The result is then
    a facet chart; without ``by`` it is a layer chart.

    Field types come from the columns, as for every Form; named x values run in the order the data
    gives. Each row is one point, so aggregate first. The chart carries its theme and is checked
    before it is returned; a sparkline has no Fallback, so one that fails is refused (ADR 0006).
    """
    require_columns("sparkline", data, [x, y] if by is None else [x, y, by])
    series = [by] if by else []  # each series is ranked and measured on its own
    require_one_row_per("sparkline", data, [x, *series])
    require_numbers("sparkline", data, [y])
    background = active_background()
    ink = INK[background]
    kind = field_type(data[x])
    order = categories(data[x]) if kind == "nominal" else alt.Undefined
    base = alt.Chart().encode(
        x=alt.X(x, type=kind, sort=order, axis=None),
        y=alt.Y(y, type="quantitative", axis=None, scale=alt.Scale(zero=False)),
    )
    line = base.mark_line(color=CONTEXT_GRAY, strokeWidth=LINE_WIDTH)
    # Rank each series' rows in the order the line is drawn in: by x, or for named x values by
    # their place in the x order. argmin and argmax pick one row each when values tie.
    rank_by = x
    if kind == "nominal":
        rank_by = "gestalt_at"
        place = f"indexof({json.dumps(order)}, datum[{json.dumps(x)}])"
        base = base.transform_calculate(gestalt_at=place)
    ranked = base.transform_window(
        gestalt_rank="row_number()", sort=[alt.SortField(rank_by)], groupby=series
    ).transform_joinaggregate(
        gestalt_count="count()",
        gestalt_min=f"argmin({y})",
        gestalt_max=f"argmax({y})",
        groupby=list[str | alt.FieldName](series),
    )
    highlighted = highlight(background == "dark")
    layers: list[alt.Chart] = [line]
    for where, in_highlight in _DOTS.values():
        color = highlighted if in_highlight else ink
        layers.append(
            ranked.transform_filter(where).mark_point(
                filled=True, size=POINT_SIZE, opacity=1, color=color
            )
        )
    single: alt.LayerChart = alt.layer(*layers, data=data).properties(width=WIDTH, height=HEIGHT)
    refusal = "sparkline() draws only sparklines that pass check(): this one fails."
    if by is None:
        return verified(finished(single, title), refusal)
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
    return verified(finished(faceted, title), refusal)
