"""The histogram Form: how one quantity's values spread, in touching bins counted from zero."""

import math
from collections.abc import Sequence
from typing import Any

import altair as alt
import numpy as np
import pandas as pd

from gestalt.fields import Value, categories, highlighted, require_columns, require_numbers
from gestalt.form import finished, verified
from gestalt.palettes import CONTEXT_GRAY
from gestalt.palettes import highlight as highlight_color
from gestalt.range_frame import frame, framed_axis
from gestalt.small_multiples import stacked
from gestalt.theme import GRID_OPACITY, INK, active_background

HEIGHT = 300
"""The plot's height in px; its width fills the container. gestalt's own, the same as
``lines.HEIGHT``, so a histogram sits beside a line chart."""
PANEL_HEIGHT = 150
"""The plot's height in px in each of several small multiples: half of ``HEIGHT``, so a few
stack within a screen, as in ``scatter``. gestalt's own choice."""
NICE_STEPS = (1, 2, 5)
"""The leading digits a bin width may take, times a power of ten, so the bin edges fall on
round numbers a reader can count in. The 1-2-5 series is gestalt's own choice, the one Vega and
most axis algorithms use for ticks."""

_START, _END, _COUNT = "gestalt_bin_start", "gestalt_bin_end", "Count"
"""The data columns of each bin: where it starts, where it ends, and how many values it holds."""


def histogram(
    data: pd.DataFrame,
    x: str,
    series: str | None = None,
    highlight: Value | Sequence[Value] | None = None,
    small_multiples: bool = False,
    title: str | None = None,
) -> alt.LayerChart | alt.VConcatChart:
    """A histogram of ``x``: bars over touching bins of one width, each as tall as the number of
    rows whose ``x`` falls in it.

    The bin width follows Freedman & Diaconis, "On the histogram as a density estimator" (1981):
    twice the interquartile range over the cube root of the number of values, which follows the
    data's spread without being pulled by its outliers. When the middle half of the values are
    all one value, so the interquartile range is zero, Sturges' rule (1926) divides the range
    into ``log2(n) + 1`` bins instead. The width is then rounded to the nearest ``NICE_STEPS``
    step and the edges fall on its multiples (gestalt's own). There is no parameter for it.

    Bars touch, since the bins are continuous, and count from zero (Cleveland & McGill,
    "Graphical perception", 1984). The x axis is a range frame from the first bin's start to the
    last bin's end, the extent the bars draw (Tufte, *The Visual Display of Quantitative
    Information*, 2nd ed., 2001, pp. 130-132; ADR 0009). The count axis starts at zero at the
    plot's bottom edge, so the frame lies along zero and is the bars' zero rule as well.
    Missing values are left out; a column of one value has no spread and is refused.

    A ``series`` is drawn only as small multiples (``small_multiples=True``), since histograms
    laid over each other hide each other: one titled panel per series, ``PANEL_HEIGHT`` px tall,
    stacked on shared bins and scales (Tufte, *Envisioning Information*, 1990), each framed to
    its own bars, in Context gray unless in Focus (as ``bars`` draws a series). ``highlight``
    names the series in Focus, in the Highlight (Few, *Now You See It*, 2009); without a series
    there is nothing to name, and it is refused. The chart carries the gestalt theme for the
    background ``use_theme()`` chose.
    """
    require_columns("histogram", data, [x] if series is None else [x, series])
    require_numbers("histogram", data, [x])
    if series is not None and not small_multiples:
        raise ValueError(
            f"histogram() draws a series as small multiples: series={series!r} was given "
            "alone; pass small_multiples=True."
        )
    if highlight is not None and series is None:
        raise ValueError(
            "histogram() puts a series in Focus: highlight= was given without series=; "
            "pass series=."
        )
    values = data[data[x].notna()]
    if values[x].nunique() < 2:
        held = "no values" if values.empty else "one value"
        raise ValueError(
            f"histogram() shows how values spread: {x!r} holds {held}; pass at least two."
        )
    edges = _edges(values[x])
    background = active_background()
    ink, strong = INK[background], highlight_color(background == "dark")
    low, high = float(edges[0]), float(edges[-1])

    def panel(
        rows: pd.DataFrame, color: str, height: int, top: int, labelled: bool, suffix: str = ""
    ) -> alt.LayerChart:
        """The bars of ``rows`` on the shared ``edges``, up to ``top`` on the count axis."""
        counts = _counted(rows[x], edges)
        place = framed_axis(_START, low, high, x, labelled)
        place["scale"]["domain"] = [low, high]
        drawn = (
            alt.Chart(counts)
            .mark_bar(color=color, binSpacing=0)
            .encode(
                x=place,
                x2=alt.X2(_END),
                y=alt.Y(
                    _COUNT,
                    type="quantitative",
                    scale=alt.Scale(zero=True, domain=[0, top], nice=True),
                    axis=alt.Axis(
                        grid=True, gridColor=CONTEXT_GRAY, gridOpacity=GRID_OPACITY, domain=False
                    ),
                ),
                y2=alt.Y2Datum(0),
            )
        )
        chart: alt.LayerChart = alt.layer(
            drawn, frame(counts, _START, _END, "x", ink, suffix)
        ).properties(width="container", height=height)
        return chart

    if series is None:
        top = int(_counted(values[x], edges)[_COUNT].max())
        chart = panel(values, strong, HEIGHT, top, labelled=True)
        return verified(
            finished(chart, title), "histogram() draws only histograms that pass check()"
        )
    groups = categories(values[series])
    focus = [] if highlight is None else highlighted("histogram", highlight, groups, series)
    subsets = [values[values[series] == group] for group in groups]
    top = max(int(_counted(rows[x], edges)[_COUNT].max()) for rows in subsets if len(rows))
    panels = [
        panel(
            rows,
            strong if group in focus else CONTEXT_GRAY,
            PANEL_HEIGHT,
            top,
            labelled=i == len(groups) - 1,
            suffix=f"_{i}",
        ).properties(title=alt.TitleParams(str(group), anchor="start", color=ink))
        for i, (group, rows) in enumerate(zip(groups, subsets, strict=True))
        if len(rows)
    ]
    return verified(
        finished(stacked(panels), title), "histogram() draws only small multiples that pass check()"
    )


def _edges(values: pd.Series) -> Any:
    """The bin edges for ``values``: multiples of a nice width from below the smallest value to
    at least the largest."""
    n = len(values)
    q1, q3 = values.quantile([0.25, 0.75])
    low, high = float(values.min()), float(values.max())
    spread = float(q3 - q1)
    width = 2 * spread / n ** (1 / 3) if spread > 0 else (high - low) / (math.log2(n) + 1)
    step = _nice(width)
    start = math.floor(low / step) * step
    count = max(1, math.ceil((high - start) / step))
    return np.round(start + step * np.arange(count + 1), 10)


def _nice(width: float) -> float:
    """``width`` rounded to the nearest ``NICE_STEPS`` step, nearest on a log scale."""
    power = 10 ** math.floor(math.log10(width))
    candidates = [d * power for d in NICE_STEPS] + [10 * power]
    return float(min(candidates, key=lambda c: abs(math.log(c / width))))


def _counted(values: pd.Series, edges: Any) -> pd.DataFrame:
    """How many ``values`` fall in each bin between ``edges``, left-closed and the last closed at
    both ends; bins holding none are left out."""
    counts, _ = np.histogram(values, bins=edges)
    bins = pd.DataFrame({_START: edges[:-1], _END: edges[1:], _COUNT: counts})
    return bins[bins[_COUNT] > 0].reset_index(drop=True)
