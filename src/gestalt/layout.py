"""Measure a chart's layout: where its labels and marks land once Vega has drawn it (ADR 0004).

Positions come from the Vega scenegraph that vl-convert computes, so no browser is needed. The
scenegraph gives a text item's anchor but not its box, so each distinct label is measured by
Vega itself (``_text_box``), with the fonts vl-convert renders with.

A label names the data mark it belongs to. Vega-Lite describes every item it draws for screen
readers ("region: East; sales: 55"), and those field values pair the two: a label names a line
when it carries the line's series (the fields that stay the same along the whole line), and a
bar, point or rule when it agrees with that item on every field the two share.
"""

import json
import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import combinations
from typing import Any, Literal

import vl_convert

Fields = Mapping[str, str]
Kind = Literal["line", "bar", "point", "rule"]
Segment = tuple[float, float, float, float]

_FAR = 1000  # px from the origin, beyond any label, for measuring a text box

# Text properties that change a label's box; every other property is position or paint.
_TEXT_SHAPE = (
    "text", "font", "fontSize", "fontWeight", "fontStyle", "align", "baseline",
    "angle", "dx", "dy", "limit", "lineHeight", "radius", "theta",
)  # fmt: skip


@dataclass(frozen=True)
class Box:
    """An axis-aligned rectangle in px, in the coordinates of the whole chart."""

    x1: float
    y1: float
    x2: float
    y2: float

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


@dataclass(frozen=True)
class Label:
    """A text mark the chart draws, with the box it covers and the fields of its datum."""

    text: str
    box: Box
    fields: Fields

    @property
    def name(self) -> str:
        return f"label '{self.text}'"


@dataclass(frozen=True)
class Shape:
    """A data mark a label can name or cover: one series' line, or one bar, point or rule.

    A line or rule is drawn as segments and has no ``boxes``; a bar or point is one box and has
    no ``segments``. ``fields`` holds the datum of each item the mark draws.
    """

    kind: Kind
    segments: tuple[Segment, ...]
    boxes: tuple[Box, ...]
    fields: tuple[Fields, ...]

    @property
    def identity(self) -> Fields:
        """The fields every item shares: a line's series, or the datum of a bar, point or rule."""
        first = self.fields[0]
        return {k: v for k, v in first.items() if all(f.get(k) == v for f in self.fields)}

    @property
    def name(self) -> str:
        values = ", ".join(self.identity.values())
        return f"{self.kind} '{values}'" if values else self.kind

    def is_named_by(self, label: Label) -> bool:
        """Whether the label belongs to this mark: it carries a line's series, or agrees with a
        bar, point or rule on every field the two share."""
        series = self.identity if self.kind == "line" else {}
        if series:
            return all(label.fields.get(k) == v for k, v in series.items())
        return any(_consistent(label.fields, f) for f in self.fields)

    def distance(self, box: Box) -> float:
        """The shortest gap between the mark and the box."""
        gaps = [box.distance(b) for b in self.boxes]
        gaps += [_segment_distance(box, s) for s in self.segments]
        return min(gaps, default=math.inf)

    def covers(self, box: Box) -> float:
        """How much of the box the mark covers: px of line inside it, or how far a bar or point
        intersects it."""
        inside = sum(_clipped_length(box, s) for s in self.segments)
        return max([inside, *(box.overlap(b) for b in self.boxes)])


def scene(spec: dict[str, Any]) -> dict[str, Any]:
    """The Vega scenegraph of a Vega-Lite spec."""
    result: dict[str, Any] = vl_convert.vegalite_to_scenegraph(spec)["scenegraph"]
    return result


def labels(root: dict[str, Any]) -> list[Label]:
    """Every visible text mark in the scenegraph, in drawing order."""
    return [
        Label(_text(item), _place(item, x, y), _fields(item))
        for mark, x, y in _marks(root)
        if mark.get("marktype") == "text" and mark.get("role") == "mark"
        for item in mark.get("items", [])
        if _text(item) and _visible(item, "fillOpacity")
    ]


def shapes(root: dict[str, Any]) -> list[Shape]:
    """Every visible line, bar, point and rule the chart draws for its data.

    Areas, arcs and other marks are not measured yet.
    """
    found = []
    for mark, x, y in _marks(root):
        kind = _KINDS.get(mark.get("marktype", ""))
        if mark.get("role") != "mark" or kind is None:
            continue
        items = [i for i in mark.get("items", []) if _visible(i, _OPACITY[kind])]
        if not items:
            continue
        if kind == "line":
            points = [(x + i["x"], y + i["y"]) for i in items if i.get("defined", True)]
            segments = tuple((*a, *b) for a, b in zip(points, points[1:], strict=False))
            found.append(Shape(kind, segments, (), tuple(_fields(i) for i in items)))
        else:
            found += [_item_shape(kind, i, x, y) for i in items]
    return found


def overlaps(found: Sequence[Label]) -> Iterator[tuple[Label, Label, float]]:
    """Each pair of labels whose boxes intersect, with how far they do."""
    for a, b in combinations(found, 2):
        depth = a.box.overlap(b.box)
        if depth > 0:
            yield a, b, depth


def coverings(
    found: Sequence[Label], marks: Sequence[Shape]
) -> Iterator[tuple[Label, Shape, float]]:
    """Each label with each data mark it does not name that covers it, and by how much."""
    for label in found:
        for mark in marks:
            if not mark.is_named_by(label) and (covered := mark.covers(label.box)) > 0:
                yield label, mark, covered


def strays(
    found: Sequence[Label], marks: Sequence[Shape], ratio: float
) -> Iterator[tuple[Label, Shape, float]]:
    """Each label that is not ``ratio`` times nearer a mark it names than the nearest mark it does
    not, with that mark and the ratio of the two distances.

    A label that names no mark, or touches one it names, has nothing to stray from; one that
    touches a mark it does not name is a covering instead.
    """
    for label in found:
        gaps = [(mark.distance(label.box), mark) for mark in marks]
        own = [gap for gap, mark in gaps if mark.is_named_by(label)]
        others = [(gap, mark) for gap, mark in gaps if not mark.is_named_by(label)]
        if not own or not others or min(own) == 0:
            continue
        gap, rival = min(others, key=lambda pair: pair[0])
        if 0 < gap < ratio * min(own):
            yield label, rival, gap / min(own)


def _marks(
    mark: dict[str, Any], x: float = 0, y: float = 0
) -> Iterator[tuple[dict[str, Any], float, float]]:
    # Each mark, with the offset of the group items it sits in: a group mark's items are groups
    # that hold further marks, offset by the group's own x and y. The root is a group mark.
    yield mark, x, y
    if mark.get("marktype") == "group":
        for group in mark.get("items", []):
            gx, gy = x + group.get("x", 0), y + group.get("y", 0)
            for child in group.get("items", []):
                yield from _marks(child, gx, gy)


_KINDS: dict[str, Kind] = {"line": "line", "rect": "bar", "symbol": "point", "rule": "rule"}
# The opacity that hides each kind of mark when it is 0, besides the item's own opacity.
_OPACITY: dict[Kind, str] = {
    "line": "strokeOpacity",
    "rule": "strokeOpacity",
    "bar": "fillOpacity",
    "point": "fillOpacity",
}


def _item_shape(kind: Kind, item: dict[str, Any], x: float, y: float) -> Shape:
    ix, iy = x + item.get("x", 0), y + item.get("y", 0)
    if kind == "rule":
        segment = (
            ix,
            iy,
            x + item.get("x2", item.get("x", 0)),
            y + item.get("y2", item.get("y", 0)),
        )
        return Shape(kind, (segment,), (), (_fields(item),))
    if kind == "point":
        half = math.sqrt(item.get("size", 64)) / 2  # Vega's symbol size is its area in px²
        box = Box(ix - half, iy - half, ix + half, iy + half)
    else:
        w, h = item.get("width", 0), item.get("height", 0)
        box = Box(min(ix, ix + w), min(iy, iy + h), max(ix, ix + w), max(iy, iy + h))
    return Shape(kind, (), (box,), (_fields(item),))


def _visible(item: dict[str, Any], paint: str) -> bool:
    return bool(item.get("opacity", 1) != 0 and item.get(paint, 1) != 0)


def _fields(item: dict[str, Any]) -> Fields:
    # Vega-Lite's description: "field: value; field: value".
    pairs = (part.partition(": ") for part in str(item.get("description", "")).split("; "))
    return {key: value for key, sep, value in pairs if sep}


def _consistent(a: Fields, b: Fields) -> bool:
    shared = a.keys() & b.keys()
    return bool(shared) and all(a[k] == b[k] for k in shared)


def _segment_distance(box: Box, segment: Segment) -> float:
    if _clipped_length(box, segment) > 0:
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


def _clipped_length(box: Box, segment: Segment) -> float:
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


def _text(item: dict[str, Any]) -> str:
    text = item.get("text", "")
    return " ".join(map(str, text)) if isinstance(text, list) else str(text)


def _place(item: dict[str, Any], x: float, y: float) -> Box:
    shape = json.dumps({k: item[k] for k in _TEXT_SHAPE if k in item}, sort_keys=True)
    x1, y1, x2, y2 = _text_box(shape)
    ax, ay = x + item.get("x", 0), y + item.get("y", 0)
    return Box(ax + x1, ay + y1, ax + x2, ay + y2)


@cache
def _text_box(shape: str) -> tuple[float, float, float, float]:
    """The box of one text item relative to its anchor, as Vega measures it.

    Vega sizes a view with ``autosize: "pad"`` to the bounds of its content, and those bounds
    always include the origin. Two copies of the text, far up-left and far down-right, put the
    origin between them, so the view's origin and size give the box's near and far edges.
    """
    props = json.loads(shape)
    marks = [
        {
            "type": "text",
            "encode": {"enter": {k: {"value": v} for k, v in {**props, "x": s, "y": s}.items()}},
        }
        for s in (-_FAR, _FAR)
    ]
    spec = {"autosize": "pad", "padding": 0, "width": 0, "height": 0, "marks": marks}
    view = vl_convert.vega_to_scenegraph(spec)
    ox, oy = view["origin"]
    return _FAR - ox, _FAR - oy, view["width"] - ox - _FAR, view["height"] - oy - _FAR
