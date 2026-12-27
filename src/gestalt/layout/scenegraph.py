"""Read what a chart draws, and where, from its Vega scenegraph.

The scenegraph gives a text item's anchor but not its box, so each distinct label is measured by
Vega itself (``_text_box``), with the fonts vl-convert renders with.

A label names the data mark it belongs to. Vega-Lite describes every item it draws for screen
readers ("region: East; sales: 55"), and those field values pair the two: a label names a line
when it carries the line's series (the fields that stay the same along the whole line), and a
bar, point or rule when it agrees with that item on every field the two share.
"""

import json
import math
import re
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal, NamedTuple

import vl_convert

from gestalt.layout.drawing import converted
from gestalt.layout.geometry import (
    Box,
    Segment,
    clipped_length,
    encloses,
    segment_distance,
)

Fields = Mapping[str, str]

Kind = Literal["line", "bar", "point", "rule"]

_FAR = 1000  # px from the origin, beyond any label, for measuring a text box

# Text properties that change a label's box; every other property is position or paint.
_TEXT_SHAPE = (
    "text", "font", "fontSize", "fontWeight", "fontStyle", "align", "baseline",
    "angle", "dx", "dy", "limit", "lineHeight", "radius", "theta",
)  # fmt: skip


@dataclass(frozen=True)
class Label:
    """A text mark the chart draws, with its box, its datum's fields and its color.

    The color it is painted in is its fill, and the opacity that fill is drawn at.
    """

    text: str
    box: Box
    fields: Fields
    fill: str = "#000000"  # Vega's default text color
    opacity: float = 1.0

    @property
    def name(self) -> str:
        """The label as a Problem names it."""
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
    def end(self) -> tuple[float, float]:
        """Where a line ends on the right.

        That is its rightmost point, the highest if several share it. On a reversed x scale that is
        where the data starts, as it is for ``label()``.
        """
        points = [p for s in self.segments for p in ((s[0], s[1]), (s[2], s[3]))]
        x, y = max(points, key=lambda p: (p[0], -p[1]))
        return x, y

    @property
    def name(self) -> str:
        """The mark as a Problem names it: its kind and the values that identify it."""
        values = ", ".join(self.identity.values())
        return f"{self.kind} '{values}'" if values else self.kind

    def is_named_by(self, label: Label) -> bool:
        """Whether the label belongs to this mark.

        It does when it carries a line's series, or agrees with a bar, point or rule on every field
        the two share.
        """
        series = self.identity if self.kind == "line" else {}
        if series:
            return all(label.fields.get(k) == v for k, v in series.items())
        return any(_consistent(label.fields, f) for f in self.fields)

    def distance(self, box: Box) -> float:
        """The shortest gap between the mark and the box."""
        gaps = [box.distance(b) for b in self.boxes]
        gaps += [segment_distance(box, s) for s in self.segments]
        return min(gaps, default=math.inf)

    def covers(self, box: Box) -> float:
        """How much of the box the mark covers, in px.

        That is the length of line inside it, or how far a bar or point intersects it.
        """
        inside = sum(clipped_length(box, s) for s in self.segments)
        return max([inside, *(box.overlap(b) for b in self.boxes)])


@dataclass(frozen=True)
class LegendEntry:
    """One entry of a legend: its label and where the label is drawn."""

    text: str
    x: float
    y: float


@dataclass(frozen=True)
class Panel:
    """One plot area of a faceted or concatenated chart, numbered in reading order."""

    name: str
    box: Box


def panels(root: dict[str, Any]) -> list[Panel]:
    """The innermost plot areas: a facet's cells, or a concatenation's views."""
    boxes = [
        Box(gx, gy, gx + group.get("width", 0), gy + group.get("height", 0))
        for mark, x, y in placed_marks(root)
        if mark.get("marktype") == "group" and _PANEL.search(mark.get("name", ""))
        for group in mark.get("items", [])
        for gx, gy in [(x + group.get("x", 0), y + group.get("y", 0))]
    ]
    # A concatenation that holds facets or further concatenations is a group with no plot area.
    plots = [b for b in boxes if b.x2 > b.x1 and b.y2 > b.y1]
    inner = [b for b in plots if not any(o != b and encloses(b, o) for o in plots)]
    ordered = sorted(inner, key=lambda b: (b.y1, b.x1))
    return [Panel(f"panel {i}", box) for i, box in enumerate(ordered, start=1)]


# Vega-Lite's names for a facet's cells and a concatenation's views. Other groups, such as the
# one that draws each series of a line chart, are not Panels.
_PANEL = re.compile(r"(^|_)cell$|(^|_)concat_\d+_group$")


@dataclass(frozen=True)
class Furniture:
    """An axis label, title, header, tick or axis line: its Vega role and its box."""

    role: str
    box: Box


def furniture(root: dict[str, Any]) -> list[Furniture]:
    """Every piece of Furniture the chart draws.

    The name of a facet's row or column takes the role ``header-label``: Vega draws it as a title,
    like the chart's own title.
    """
    found = []
    for mark, x, y, within in _walk(root, 0, 0, ()):
        role = mark.get("role", "")
        if any(r.endswith("-header") for r in within) and role == "title-text":
            role = "header-label"
        if mark.get("marktype") == "text" and role != "mark":
            found += [Furniture(role, _place(i, x, y)) for i in mark.get("items", []) if _text(i)]
        elif mark.get("marktype") == "rule" and role in ("axis-tick", "axis-domain"):
            found += [Furniture(role, _rule_box(item, x, y)) for item in mark.get("items", [])]
    return found


def _rule_box(item: dict[str, Any], x: float, y: float) -> Box:
    """The box a rule item covers, in the coordinates of the whole chart."""
    x1, y1 = x + item.get("x", 0), y + item.get("y", 0)
    x2, y2 = x + item.get("x2", item.get("x", 0)), y + item.get("y2", item.get("y", 0))
    return Box(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))


@dataclass(frozen=True)
class View:
    """One of the charts a concatenation joins, as drawn, in Vega-Lite's own word.

    It holds its name, the box it draws in (plot areas, axes, labels and titles), and its own views
    when it is a concatenation too. A view is named by where it sits: ``view 2`` is the second,
    ``view 2.1`` the first inside that one. In a Dashboard, the views are its Parts, numbered as
    given.
    """

    name: str
    box: Box
    views: tuple["View", ...]


def views(root: dict[str, Any]) -> list[View]:
    """The views of the chart's concatenation, in order; none for a chart that is not one."""
    top = root.get("items", [])
    return _views_in(top[0], top[0].get("x", 0), top[0].get("y", 0)) if top else []


def around(root: dict[str, Any], x: float, y: float) -> Box | None:
    """The box of the innermost view of the chart's concatenation that holds ``(x, y)``.

    ``None`` for a chart that is not a concatenation, or a point outside its views.
    """
    found: View | None = None
    level: Sequence[View] = views(root)
    while inside := [v for v in level if v.box.contains(x, y)]:
        found, level = inside[0], inside[0].views
    return None if found is None else found.box


# Vega-Lite's name for the group of one view of a concatenation, holding its index there.
_VIEW = re.compile(r"(^|_)concat_\d+_group$")


def _views_in(group: dict[str, Any], x: float, y: float) -> list[View]:
    found = []
    for mark in group.get("items", []):
        name = mark.get("name", "")
        if mark.get("marktype") != "group" or not _VIEW.search(name):
            continue
        for item in mark.get("items", []):
            ix, iy = x + item.get("x", 0), y + item.get("y", 0)
            box = _drawn_box({"marktype": "group", "items": [item]}, x, y)
            found.append(View(view_name(name), box, tuple(_views_in(item, ix, iy))))
    return found


def _drawn_box(mark: dict[str, Any], x: float, y: float) -> Box:
    """The box everything in ``mark`` draws in: its plot areas, text and rules."""
    boxes = []
    for found, mx, my, _ in _walk(mark, x, y, ()):
        items = found.get("items", [])
        if found.get("marktype") == "group":
            boxes += [
                Box(mx + g.get("x", 0), my + g.get("y", 0),
                    mx + g.get("x", 0) + g["width"], my + g.get("y", 0) + g["height"])
                for g in items if g.get("width") and g.get("height")
            ]  # fmt: skip
        elif found.get("marktype") == "text":
            boxes += [_place(item, mx, my) for item in items if _text(item)]
        elif found.get("marktype") == "rule":
            boxes += [_rule_box(item, mx, my) for item in items]
    if not boxes:
        return Box(x, y, x, y)
    return Box(
        min(b.x1 for b in boxes), min(b.y1 for b in boxes),
        max(b.x2 for b in boxes), max(b.y2 for b in boxes),
    )  # fmt: skip


def view_name(name: str) -> str:
    """A view's name by where it sits, ``view 2.1``, from its Vega-Lite name.

    A Vega-Lite name reads ``concat_1_concat_0_group``.
    """
    return "view " + ".".join(str(int(i) + 1) for i in re.findall(r"concat_(\d+)", name))


def legends(root: dict[str, Any]) -> list[list[LegendEntry]]:
    """Each legend's entries, in the legend's own order.

    Vega fills a legend down each column in turn, so its order is column by column: top to bottom in
    one column, left to right in one row.
    """
    found = []
    for mark, x, y in placed_marks(root):
        if mark.get("role") != "legend" or mark.get("marktype") != "group":
            continue
        for legend in mark.get("items", []):
            lx, ly = x + legend.get("x", 0), y + legend.get("y", 0)
            entries = [
                LegendEntry(str(item["text"]), mx + item.get("x", 0), my + item.get("y", 0))
                for child in legend.get("items", [])
                for inner, mx, my in placed_marks(child, lx, ly)
                if inner.get("role") == "legend-label"
                for item in inner.get("items", [])
                if item.get("text") is not None
            ]
            found.append(sorted(entries, key=lambda e: (round(e.x), e.y)))
    return found


def plot_area(root: dict[str, Any]) -> Box:
    """The plot area of a chart drawn in one view."""
    view = root["items"][0]
    x, y = view.get("x", 0), view.get("y", 0)
    return Box(x, y, x + view.get("width", 0), y + view.get("height", 0))


def series_of(fields: Fields, titles: Collection[str]) -> str | None:
    """The value of the first of ``titles`` that ``fields`` holds."""
    return next((fields[t] for t in titles if t in fields), None)


def labels(root: dict[str, Any]) -> list[Label]:
    """Every visible text mark in the scenegraph, in drawing order."""
    return [
        Label(_text(item), _place(item, x, y), item_fields(item), *_paint(item))
        for mark, x, y in placed_marks(root)
        if mark.get("marktype") == "text" and mark.get("role") == "mark"
        for item in mark.get("items", [])
        if _text(item) and _visible(item, "fillOpacity")
    ]


def shapes(root: dict[str, Any]) -> list[Shape]:
    """Every visible line, bar, point and rule the chart draws for its data.

    Areas, arcs and other marks are not measured yet.
    """
    found = []
    for mark, x, y in placed_marks(root):
        kind = _KINDS.get(mark.get("marktype", ""))
        if mark.get("role") != "mark" or kind is None:
            continue
        items = [i for i in mark.get("items", []) if _visible(i, _OPACITY[kind])]
        if not items:
            continue
        if kind == "line":
            points = [(x + i["x"], y + i["y"]) for i in items if i.get("defined", True)]
            segments = tuple((*a, *b) for a, b in zip(points, points[1:], strict=False))
            found.append(Shape(kind, segments, (), tuple(item_fields(i) for i in items)))
        else:
            found += [_item_shape(kind, i, x, y) for i in items]
    return found


FRAME = "gestalt_range_frame"
"""The name of the rules that draw a range frame, followed by ``_x`` or ``_y`` (ADR 0009)."""


def frame_name(axis: Literal["x", "y"], suffix: str = "") -> str:
    """The name of a range frame's rules along ``axis``.

    ``suffix`` tells apart the frames of several panels, since Vega-Lite draws marks of one name as
    one.
    """
    return f"{FRAME}_{axis}{suffix}"


def frame_axis(name: str) -> Literal["x", "y"] | None:
    """The axis a mark named ``name`` frames, or ``None`` if it is no range frame.

    Vega-Lite adds ``_marks`` to a mark's name.
    """
    if name.startswith(frame_name("x")):
        return "x"
    if name.startswith(frame_name("y")):
        return "y"
    return None


class Frame(NamedTuple):
    """A range frame along one axis, and the extent of the data marks it frames, in px."""

    axis: Literal["x", "y"]
    start: float
    end: float
    data_start: float
    data_end: float


def frames(root: dict[str, Any]) -> list[Frame]:
    """Each range frame the chart draws, with the extent of the data marks it frames.

    The extent runs along the frame's axis, over the data marks in its own Panel: the centres of
    points, the vertices of lines and the edges of bars.
    """
    panels: dict[tuple[float, float], list[dict[str, Any]]] = {}
    for mark, x, y in placed_marks(root):
        if mark.get("role") == "mark":
            panels.setdefault((x, y), []).append(mark)
    found = []
    for (x, y), marks in panels.items():
        drawn = [m for m in marks if frame_axis(str(m.get("name", ""))) is None]
        for mark in marks:
            axis = frame_axis(str(mark.get("name", "")))
            if axis is None or mark.get("marktype") != "rule":
                continue
            offset = x if axis == "x" else y
            extent = _extent(drawn, axis, offset)
            if extent is None:
                continue
            for item in mark.get("items", []):
                ends = (item.get(axis, 0), item.get(f"{axis}2", item.get(axis, 0)))
                found.append(Frame(axis, offset + min(ends), offset + max(ends), *extent))
    return found


def _extent(
    marks: Sequence[dict[str, Any]], axis: Literal["x", "y"], offset: float
) -> tuple[float, float] | None:
    """The smallest and largest position along ``axis`` of the data the marks draw."""
    size = "width" if axis == "x" else "height"
    positions = []
    for mark in marks:
        kind = _KINDS.get(mark.get("marktype", ""))
        if kind not in ("point", "line", "bar"):
            continue
        for item in mark.get("items", []):
            at = offset + item.get(axis, 0)
            positions += [at, at + item.get(size, 0)] if kind == "bar" else [at]
    return (min(positions), max(positions)) if positions else None


def placed_marks(
    mark: dict[str, Any], x: float = 0, y: float = 0
) -> Iterator[tuple[dict[str, Any], float, float]]:
    """Each mark, with the offset of the group items it sits in."""
    for found, mx, my, _ in _walk(mark, x, y, ()):
        yield found, mx, my


def _walk(
    mark: dict[str, Any], x: float, y: float, within: tuple[str, ...]
) -> Iterator[tuple[dict[str, Any], float, float, tuple[str, ...]]]:
    # Each mark, with the offset of the group items it sits in and the roles of the group marks
    # around it: a group mark's items are groups that hold further marks, offset by the group's
    # own x and y. The root is a group mark.
    yield mark, x, y, within
    if mark.get("marktype") == "group":
        inside = (*within, mark.get("role", ""))
        for group in mark.get("items", []):
            gx, gy = x + group.get("x", 0), y + group.get("y", 0)
            for child in group.get("items", []):
                yield from _walk(child, gx, gy, inside)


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
        return Shape(kind, (segment,), (), (item_fields(item),))
    if kind == "point":
        half = math.sqrt(item.get("size", 64)) / 2  # Vega's symbol size is its area in px²
        box = Box(ix - half, iy - half, ix + half, iy + half)
    else:
        w, h = item.get("width", 0), item.get("height", 0)
        box = Box(min(ix, ix + w), min(iy, iy + h), max(ix, ix + w), max(iy, iy + h))
    return Shape(kind, (), (box,), (item_fields(item),))


def _paint(item: dict[str, Any]) -> tuple[str, float]:
    return str(item.get("fill", "#000000")), item.get("opacity", 1) * item.get("fillOpacity", 1)


def _visible(item: dict[str, Any], paint: str) -> bool:
    return bool(item.get("opacity", 1) != 0 and item.get(paint, 1) != 0)


def item_fields(item: dict[str, Any]) -> Fields:
    """The fields of an item's datum, from Vega-Lite's description: "field: value; field: value"."""
    pairs = (part.partition(": ") for part in str(item.get("description", "")).split("; "))
    return {key: value for key, sep, value in pairs if sep}


def _consistent(a: Fields, b: Fields) -> bool:
    shared = a.keys() & b.keys()
    return bool(shared) and all(a[k] == b[k] for k in shared)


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
    view = converted(vl_convert.vega_to_scenegraph, spec)
    ox, oy = view["origin"]
    return _FAR - ox, _FAR - oy, view["width"] - ox - _FAR, view["height"] - oy - _FAR
