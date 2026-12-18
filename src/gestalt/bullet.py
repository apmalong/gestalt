"""Bullet graphs: one measure against a target and a few qualitative bands (Few, 2006)."""

from collections.abc import Sequence
from typing import Any

import altair as alt
import pandas as pd

from gestalt.fields import require_columns, require_numbers, require_one_row_per
from gestalt.form import finished, verified
from gestalt.palettes import band_colors, bands
from gestalt.theme import INK, SPACING, active_background

BAND_HEIGHT = 24
"""Height of the bands, in px: the full height of one bullet. Few (2006), "Bullet Graph Design
Specification": a bullet is compact, about the height of a line of a table."""
MEASURE_HEIGHT = 8
"""Height of the measure bar, in px. Few (2006), "Bullet Graph Design Specification": the measure
is a bar about a third as tall as the bands, so it reads over them."""
TARGET_LENGTH = 16
"""Length of the target tick, in px. Few (2006): the comparative measure is a short line
perpendicular to the bar, taller than the measure but shorter than the bands."""
TARGET_THICKNESS = 2
"""Thickness of the target tick, in px: Few (2006) draws it as a line, about as thin as text."""
LABEL_GAP = SPACING[1]
"""Space between a bullet's name and its bands, in px: one step of the Spacing scale, so the name
groups with its own bullet (proximity: Kubovy, Holcombe & Wagemans, 1998, via Wagemans et al.,
2012; ADR 0004)."""
ROW_GAP = SPACING[2]
"""Space between two bullets, in px, beyond the axis each one draws: the step above LABEL_GAP, so
each bullet reads as one Group with its own name and axis (proximity: Kubovy, Holcombe &
Wagemans, 1998, via Wagemans et al., 2012; ADR 0004)."""

_ORDER = "gestalt_bullet_order"
MIN_RANGES = 2
MAX_RANGES = len(bands().colors)


def bullet(
    data: pd.DataFrame,
    x: str,
    y: str,
    target: str,
    ranges: Sequence[str],
    title: str | None = None,
) -> alt.FacetChart:
    """A horizontal bullet graph with one row per row of ``data``, named by ``y`` at the left.

    Few (2006), "Bullet Graph Design Specification": a compact replacement for a gauge. The
    measure (``x``) is a thin bar in ink, the target a short perpendicular tick in ink, and
    behind them the qualitative bands in grays (``palettes.bands``). ``ranges`` names 2 to 5
    columns holding each band's upper bound, from the worst range to the best. The worst range
    takes the band farthest from the background; the others take the bands nearest it, so the
    bands stay quiet behind the measure. Each row has its own x scale, as in Few's
    specification, because the rows of a bullet graph usually measure different things.

    ``data`` has one row per bullet, so each name in ``y`` must be unique: aggregate first. The
    names are axis labels in ink rather than context gray, because they say what each bullet
    measures (Few, 2006: the label is part of the graph, read first); so the axes carry no
    titles, as in Few's specification. ``x``, ``target`` and ``ranges`` hold numbers. The chart
    carries its theme and is checked before it is returned; a bullet graph has no Fallback, so
    one that fails is refused (ADR 0006).
    """
    if not MIN_RANGES <= len(ranges) <= MAX_RANGES:
        raise ValueError(
            f"bullet() draws one band per range: {len(ranges)} ranges given; pass "
            f"{MIN_RANGES} to {MAX_RANGES}."
        )
    require_columns("bullet", data, [x, y, target, *ranges])
    require_one_row_per("bullet", data, [y])
    require_numbers("bullet", data, [x, target, *ranges])
    background = active_background()
    colors = band_colors(len(ranges), background == "dark")
    ink = INK[background]
    # The name sits on each bullet's own y axis: axis labels right-align against the plot, where
    # Vega-Lite's left-hand facet labels do not line up.
    name_axis = alt.Y(
        f"{y}:N",
        title=None,
        axis=alt.Axis(domain=False, labelColor=ink, labelPadding=LABEL_GAP),
    )

    # Folded widest first, so each narrower band is drawn over the wider ones behind it.
    band_layer = (
        alt.Chart()
        .transform_fold(list(reversed(ranges)), as_=["band", "upper"])
        .mark_bar(size=BAND_HEIGHT)
        .encode(
            x=_x("upper", stack=None),
            y=name_axis,
            color=alt.Color(
                "band:N", scale=alt.Scale(domain=list(ranges), range=colors), legend=None
            ),
        )
    )
    measure = alt.Chart().mark_bar(size=MEASURE_HEIGHT, color=ink).encode(x=_x(x), y=name_axis)
    target_tick = (
        alt.Chart()
        .mark_tick(size=TARGET_LENGTH, thickness=TARGET_THICKNESS, color=ink, opacity=1)
        .encode(x=_x(target), y=name_axis)
    )
    one_bullet = alt.layer(band_layer, measure, target_tick, data=data).properties(
        height=BAND_HEIGHT
    )
    header = alt.Header(title=None, labels=False)
    # Rows keep the order of the data: a facet would otherwise sort them by label.
    order = alt.EncodingSortField(_ORDER, op="min")
    faceted: alt.FacetChart = (
        one_bullet.facet(row=alt.Row(f"{y}:N", sort=order, header=header), spacing=ROW_GAP)
        .transform_window(window=[alt.WindowFieldDef.from_dict({"op": "row_number", "as": _ORDER})])
        .resolve_scale(x="independent", y="independent")
    )
    return verified(
        finished(faceted, title),
        "bullet() draws only bullet graphs that pass check(): this one fails.",
    )


def _x(field: str, **settings: Any) -> alt.X:
    """A quantitative x with no title or gridlines: each bullet's axis carries only its numbers."""
    return alt.X(f"{field}:Q", title=None, axis=alt.Axis(grid=False), **settings)
