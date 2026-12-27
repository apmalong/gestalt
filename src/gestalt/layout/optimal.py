"""The best aspect ratio for lines (banking), and the least move that spaces labels apart."""

import math
from collections.abc import Sequence
from statistics import median

Line = Sequence[tuple[float, float]]
"""A line as its (x, y) points in data units, in the order it is drawn."""


def banked_ratio(lines: Sequence[Line]) -> float | None:
    """The width:height that arc-length banking gives ``lines``, or ``None`` without slopes.

    Each line is a sequence of (x, y) points in data units. They have no slopes to bank when there
    is no segment, or every point at one x or one y.

    Talbot, Gerth & Hanrahan, "Arc Length-Based Aspect Ratio Selection" (2011), eq. 1: with both
    axes normalized by the range of the data, the ratio is the one that draws all segments of
    all lines shortest for a plot of fixed area. A segment (dx, dy) drawn at ratio r is
    sqrt(r dx² + dy² / r) long; the sum is convex in log r, so a golden-section search finds the
    minimum (Kiefer, "Sequential minimax search for a maximum", 1953).
    """
    segments = [pair for line in lines for pair in zip(line, line[1:], strict=False)]
    points = [point for line in lines for point in line]
    if not segments:
        return None
    xs, ys = [x for x, _ in points], [y for _, y in points]
    width, height = max(xs) - min(xs), max(ys) - min(ys)
    if width == 0 or height == 0:
        return None
    steps = [((x2 - x1) / width, (y2 - y1) / height) for (x1, y1), (x2, y2) in segments]

    def length(log_ratio: float) -> float:
        ratio = math.exp(log_ratio)
        return sum(math.sqrt(ratio * dx * dx + dy * dy / ratio) for dx, dy in steps)

    low, high = -_LOG_RATIO_BOUND, _LOG_RATIO_BOUND
    golden = (math.sqrt(5) - 1) / 2
    while high - low > 1e-9:
        left, right = high - golden * (high - low), low + golden * (high - low)
        low, high = (low, right) if length(left) < length(right) else (left, high)
    return math.exp((low + high) / 2)


_LOG_RATIO_BOUND = math.log(1e6)  # ratios searched, from 1:1e6 to 1e6:1, far past any chart


def spread(
    centers: Sequence[float], heights: Sequence[float], gap: float, top: float, bottom: float
) -> list[float]:
    """New centers for boxes stacked top to bottom, ``gap`` apart, moved the least total distance.

    The boxes keep their order and stay between ``top`` and ``bottom``. When they cannot all fit,
    the gaps shrink alike, so the boxes overlap as evenly as they must.

    Once each center is offset by the room the boxes above it need, ordered minimum gaps become a
    nondecreasing sequence: isotonic regression, here under absolute distance, then clipped to the
    bounds, which keeps it the nearest such sequence.
    """
    if not centers:
        return []
    needed = [0.0]
    for above, below in zip(heights, heights[1:], strict=False):
        needed.append(needed[-1] + (above + below) / 2 + gap)
    first, last = top + heights[0] / 2, bottom - heights[-1] / 2
    if needed[-1] > last - first:
        shrink = max(0.0, last - first) / needed[-1]
        needed = [n * shrink for n in needed]
    pooled = _pool([c - n for c, n in zip(centers, needed, strict=True)])
    low, high = first, last - needed[-1]
    return [min(max(q, low), high) + n for q, n in zip(pooled, needed, strict=True)]


def _pool(values: Sequence[float]) -> list[float]:
    """The nondecreasing sequence nearest ``values`` in total absolute distance.

    It is found by pooling adjacent violators, each pool taking the median of its values (Robertson,
    Wright & Dykstra, *Order Restricted Statistical Inference*, 1988, on isotonic regression under
    absolute error).
    """
    pools: list[list[float]] = []
    for value in values:
        pools.append([value])
        while len(pools) > 1 and median(pools[-2]) > median(pools[-1]):
            last = pools.pop()
            pools[-1] = pools[-1] + last
    return [median(pool) for pool in pools for _ in pool]
