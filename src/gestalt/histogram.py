"""The histogram Form: how one quantity's values spread, in touching bins counted from zero."""

import math
from collections.abc import Sequence

import altair as alt
import numpy as np
import numpy.typing as npt
import pandas as pd

from gestalt.fields import (
    Value,
    categories,
    dates_as_names,
    drawn_columns,
    highlighted,
    require_numbers,
    require_series,
    require_series_values,
)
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
MAX_BINS = 64
"""The most bins a histogram takes: a wider nice step is taken until the bins fit, so on a
phone's 390px each bar stays about ``SPACING[0]`` px wide or more. One far outlier would
otherwise stretch Freedman-Diaconis bins into thousands of bars too thin to see. gestalt's own
number."""

Edges = npt.NDArray[np.float64]
"""The edges of a histogram's bins, left to right."""

_START, _END, _COUNT = "gestalt_bin_start", "gestalt_bin_end", "Count"
"""The data columns of each bin: where it starts, where it ends, and how many values it holds."""


def histogram(
    data: pd.DataFrame,
    x: str,
    *,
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
    into ``log2(n) + 1`` bins instead (Sturges, "The choice of a class interval", 1926). The
    width is then rounded to the nearest ``NICE_STEPS`` step and the edges fall on its
    multiples; whole numbers take bins at least 1 wide, since a narrower bin leaves gaps between
    the values; and no more than ``MAX_BINS`` bins are drawn (gestalt's own). Each bin holds its
    start and not its end. There is no parameter for any of this.

    Bars touch, since the bins are continuous, and count from zero (Cleveland & McGill,
    "Graphical perception", 1984). The x axis is a range frame from the first bin's start to the
    last bin's end, the extent the bars draw (Tufte, *The Visual Display of Quantitative
    Information*, 2nd ed., 2001, pp. 130-132; ADR 0009). The count axis starts at zero at the
    plot's bottom edge, so the frame lies along zero and is the bars' zero rule as well. The
    count axis rounds its top up and draws light gridlines, as ``bars`` does (gestalt's own).
    Each row is one value, so the data is not aggregated first. Missing values are left out; a
    column of one value has no spread and is refused, as is an infinity.

    A ``series`` is drawn only as small multiples (``small_multiples=True``), since histograms
    laid over each other hide each other: one titled panel per series, ``PANEL_HEIGHT`` px tall,
    stacked on shared bins and scales (Tufte, *Envisioning Information*, 1990), each framed to
    its own bars, in Context gray unless in Focus (as ``bars`` draws a series). ``highlight``
    names the series in Focus, in the Highlight (Few, *Now You See It*, 2009); without a series
    there is nothing to name, and it is refused. The chart carries the gestalt theme for the
    background ``use_theme()`` chose.

    ``small_multiples=True`` without a ``series`` is refused, since it draws a panel per series;
    so is a series column holding missing values, since a series is named by its value: a date
    by its day, and its time unless that is midnight.
    """
    data = drawn_columns("histogram", data, [x] if series is None else [x, series])
    require_numbers("histogram", data, [x])
    require_series(
        "histogram",
        series,
        highlight=highlight,
        small_multiples=small_multiples,
        multiples_only=True,
    )
    require_series_values("histogram", data, series)
    data, highlight = dates_as_names(data, series, highlight, [x])
    if np.isinf(data[x]).any():
        raise ValueError(
            f"histogram() counts finite values: {x!r} holds an infinity; drop it from the data."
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
        counts: pd.DataFrame, color: str, height: int, top: int, labelled: bool, suffix: str = ""
    ) -> alt.LayerChart:
        """The bars of ``counts`` on the shared ``edges``, up to ``top`` on the count axis."""
        place = framed_axis(_START, low, high, x, labelled, fixed=True)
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
        counts = _counted(values[x], edges)
        chart = panel(counts, strong, HEIGHT, int(counts[_COUNT].max()), labelled=True)
        return verified(
            finished(chart, title, "histogram"),
            "histogram() draws only histograms that pass check()",
        )
    present = set(values[series])
    groups = [group for group in categories(values[series]) if group in present]
    focus = [] if highlight is None else highlighted("histogram", highlight, groups, series)
    counted = [_counted(values[values[series] == group][x], edges) for group in groups]
    top = max(int(counts[_COUNT].max()) for counts in counted)
    panels = [
        panel(
            counts,
            strong if group in focus else CONTEXT_GRAY,
            PANEL_HEIGHT,
            top,
            labelled=i == len(groups) - 1,
            suffix=f"_{i}",
        ).properties(title=alt.TitleParams(str(group), anchor="start", color=ink))
        for i, (group, counts) in enumerate(zip(groups, counted, strict=True))
    ]
    return verified(
        finished(stacked(panels), title, "histogram"),
        "histogram() draws only small multiples that pass check()",
    )


def _edges(values: pd.Series) -> Edges:
    """The bin edges for ``values``: multiples of a nice width from at or below the smallest
    value to past the largest, so the largest lies inside the last bin."""
    n = len(values)
    q1, q3 = values.quantile([0.25, 0.75])
    low, high = float(values.min()), float(values.max())
    spread = float(q3 - q1)
    width = 2 * spread / n ** (1 / 3) if spread > 0 else (high - low) / (math.log2(n) + 1)
    step = _nice(width)
    if (values % 1 == 0).all():
        step = max(step, 1.0)
    while (high - low) / step >= MAX_BINS:
        step = _next_nice(step)
    start = math.floor(low / step) * step
    count = math.floor((high - start) / step) + 1
    edges: Edges = np.round(start + step * np.arange(count + 1), 10)
    return edges


def _nice(width: float) -> float:
    """``width`` rounded to the nearest ``NICE_STEPS`` step, nearest on a log scale."""
    power = 10 ** math.floor(math.log10(width))
    candidates = [d * power for d in NICE_STEPS] + [10 * power]
    return float(min(candidates, key=lambda c: abs(math.log(c / width))))


def _next_nice(step: float) -> float:
    """The next ``NICE_STEPS`` step wider than ``step``."""
    power = 10 ** math.floor(math.log10(step))
    return float(next(c for c in [d * power for d in NICE_STEPS] + [10 * power] if c > step))


def _counted(values: pd.Series, edges: Edges) -> pd.DataFrame:
    """How many ``values`` fall in each bin between ``edges``, each bin holding its start but
    not its end (the largest value lies inside the last); bins holding none are left out."""
    counts, _ = np.histogram(values, bins=edges)
    bins = pd.DataFrame({_START: edges[:-1], _END: edges[1:], _COUNT: counts})
    return bins[bins[_COUNT] > 0].reset_index(drop=True)
