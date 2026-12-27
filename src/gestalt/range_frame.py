"""Tufte's range frame: an axis line only as long as the data's extent (ADR 0009)."""

from typing import Any, Literal

import altair as alt
import pandas as pd

from gestalt.layout import frame_name
from gestalt.theme import SPACING

TICK_COUNT = 5
"""About how many ticks a framed axis takes: few, since the range frame already shows the
data's extent (Tufte, *The Visual Display of Quantitative Information*, 2nd ed., 2001, p. 130,
keeps a range frame's ticks sparse). gestalt's own number."""


def framed_axis(
    field: str, low: float, high: float, title: str, labelled: bool = True, fixed: bool = False
) -> dict[str, Any]:
    """A quantity along one axis whose data runs from ``low`` to ``high``.

    It has a scale spanning the data, padded ``SPACING[1]`` px so the outermost marks clear the
    frame, and no axis line, since the range frame draws it. The padding widens the scale past the
    data, so labels outside the data's range are left blank (ADR 0009); the theme draws no tick
    marks. Labelled, with ``title``, only if ``labelled``. A ``fixed`` scale runs from ``low`` to
    ``high`` itself, for marks that do not reach them all in every panel (a histogram's shared
    bins).
    """
    scale = {"domain": [low, high]} if fixed else {}
    outside = f"datum.value < {low!r} || datum.value > {high!r}"
    return {
        "field": field,
        "type": "quantitative",
        "scale": {"zero": False, "nice": False, "padding": SPACING[1]} | scale,
        "axis": {
            "domain": False,
            "grid": False,
            "tickCount": TICK_COUNT,
            "labelExpr": f"{outside} ? '' : datum.label",
            "labels": labelled,
            "title": title if labelled else None,
        },
    }


def frame(
    data: pd.DataFrame,
    start: str,
    end: str,
    axis: Literal["x", "y"],
    ink: str,
    suffix: str = "",
) -> alt.Chart:
    """The range frame along ``axis``, from the ``start`` field to the ``end`` field.

    It is a rule in ink from the smallest value of the ``start`` field to the largest of the ``end``
    field (one field for points, each bar's two ends for bars), at the plot's bottom (x) or left (y)
    edge, named for ``check()`` (ADR 0009). ``suffix`` tells apart the frames of several panels.
    """
    across = {"y": alt.value("height")} if axis == "x" else {"x": alt.value(0)}
    ends = {
        axis: {"field": start, "aggregate": "min", "type": "quantitative"},
        f"{axis}2": {"field": end, "aggregate": "max"},
    }
    rule: alt.Chart = (
        alt.Chart(data)
        .mark_rule(color=ink)
        .encode(**ends, **across)
        .properties(name=frame_name(axis, suffix))
    )
    return rule
