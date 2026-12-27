"""Boxes and segments in px, and how far apart they are."""

import math
from dataclasses import dataclass

Segment = tuple[float, float, float, float]


@dataclass(frozen=True)
class Box:
    """An axis-aligned rectangle in px, in the coordinates of the whole chart."""

    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def middle(self) -> float:
        """Its vertical center."""
        return (self.y1 + self.y2) / 2

    def contains(self, x: float, y: float) -> bool:
        """Whether the point ``(x, y)`` lies inside it or on its edge."""
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2

    @property
    def height(self) -> float:
        """Its height in px."""
        return self.y2 - self.y1

    def overlap(self, other: "Box") -> float:
        """How far the two boxes intersect: the smaller of the two overlaps, 0 when apart."""
        across = min(self.x2, other.x2) - max(self.x1, other.x1)
        down = min(self.y2, other.y2) - max(self.y1, other.y1)
        return max(0.0, min(across, down))

    def distance(self, other: "Box") -> float:
        """The shortest gap between the two boxes, 0 when they touch or intersect."""
        across = max(0.0, other.x1 - self.x2, self.x1 - other.x2)
        down = max(0.0, other.y1 - self.y2, self.y1 - other.y2)
        return math.hypot(across, down)


def near_edge(box: Box, across: bool) -> float:
    """Where ``box`` starts: its left edge ``across`` the chart, or else its top."""
    return box.x1 if across else box.y1


def far_edge(box: Box, across: bool) -> float:
    """Where ``box`` ends: its right edge ``across`` the chart, or else its bottom."""
    return box.x2 if across else box.y2


def in_line(a: Box, b: Box, across: bool) -> bool:
    """Whether two boxes sit side by side (``across``), or else one above the other.

    Side by side means overlapping vertically; one above the other, horizontally.
    """
    if across:
        return a.y1 < b.y2 and b.y1 < a.y2
    return a.x1 < b.x2 and b.x1 < a.x2


def encloses(outer: Box, inner: Box) -> bool:
    """Whether ``inner`` lies wholly inside ``outer``, edges included."""
    return (
        outer.x1 <= inner.x1 and outer.y1 <= inner.y1
        and outer.x2 >= inner.x2 and outer.y2 >= inner.y2
    )  # fmt: skip


def segment_distance(box: Box, segment: Segment) -> float:
    """The shortest gap between the box and the segment, 0 when they touch."""
    if clipped_length(box, segment) > 0:
        return 0.0
    x1, y1, x2, y2 = segment
    ends = [_point_distance(box, x1, y1), _point_distance(box, x2, y2)]
    corners = [(box.x1, box.y1), (box.x2, box.y1), (box.x1, box.y2), (box.x2, box.y2)]
    return min(ends + [_to_segment(cx, cy, segment) for cx, cy in corners])


def _point_distance(box: Box, x: float, y: float) -> float:
    return box.distance(Box(x, y, x, y))


def _to_segment(px: float, py: float, segment: Segment) -> float:
    x1, y1, x2, y2 = segment
    dx, dy = x2 - x1, y2 - y1
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def clipped_length(box: Box, segment: Segment) -> float:
    """The length of the segment inside the box (Liang–Barsky clipping)."""
    x1, y1, x2, y2 = segment
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - box.x1), (dx, box.x2 - x1), (-dy, y1 - box.y1), (dy, box.y2 - y1)):
        if p == 0:
            if q < 0:
                return 0.0
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    return max(0.0, t1 - t0) * math.hypot(dx, dy)
