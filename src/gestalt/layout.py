"""Measure a chart's layout: where its labels and marks land once Vega has drawn it (ADR 0004).

Positions come from the Vega scenegraph that vl-convert computes, so no browser is needed. The
scenegraph gives a text item's anchor but not its box, so each distinct label is measured by
Vega itself (``_text_box``), with the fonts vl-convert renders with.

A label names the data mark it belongs to. Vega-Lite describes every item it draws for screen
readers ("region: East; sales: 55"), and those field values pair the two: a label names a line
when it carries the line's series (the fields that stay the same along the whole line), and a
bar, point or rule when it agrees with that item on every field the two share.

A Panel is one plot area of a faceted or concatenated chart. Axis labels, ticks, titles and
headers are Furniture: not data, but they take up room between Panels.
"""

import json
import math
import re
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import combinations
from typing import Any, Literal, NamedTuple

import vl_convert

Fields = Mapping[str, str]
Kind = Literal["line", "bar", "point", "rule"]
Segment = tuple[float, float, float, float]
Line = Sequence[tuple[float, float]]
"""A line as its (x, y) points in data units, in the order it is drawn."""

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

    @property
    def middle(self) -> float:
        """Its vertical center."""
        return (self.y1 + self.y2) / 2

    def contains(self, x: float, y: float) -> bool:
        """Whether the point ``(x, y)`` lies inside it or on its edge."""
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2

    @property
    def height(self) -> float:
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


@dataclass(frozen=True)
class Label:
    """A text mark the chart draws, with the box it covers, the fields of its datum, and the
    color it is painted in: its fill, and the opacity that fill is drawn at."""

    text: str
    box: Box
    fields: Fields
    fill: str = "#000000"  # Vega's default text color
    opacity: float = 1.0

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
    def end(self) -> tuple[float, float]:
        """Where a line ends on the right: its rightmost point, the highest if several share it.
        On a reversed x scale that is where the data starts, as it is for ``label()``."""
        points = [p for s in self.segments for p in ((s[0], s[1]), (s[2], s[3]))]
        x, y = max(points, key=lambda p: (p[0], -p[1]))
        return x, y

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
        for mark, x, y in _marks(root)
        if mark.get("marktype") == "group" and _PANEL.search(mark.get("name", ""))
        for group in mark.get("items", [])
        for gx, gy in [(x + group.get("x", 0), y + group.get("y", 0))]
    ]
    # A concatenation that holds facets or further concatenations is a group with no plot area.
    plots = [b for b in boxes if b.x2 > b.x1 and b.y2 > b.y1]
    inner = [b for b in plots if not any(o != b and _contains(b, o) for o in plots)]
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
    """Every piece of Furniture the chart draws. The name of a facet's row or column takes the
    role ``header-label``: Vega draws it as a title, like the chart's own title."""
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
    """One of the charts a concatenation joins, as drawn, in Vega-Lite's own word: its name, the
    box it draws in (plot areas, axes, labels and titles), and its own views when it is a
    concatenation too. A view is named by where it sits: ``view 2`` is the second, ``view 2.1``
    the first inside that one. In a Dashboard, the views are its Parts, numbered as given."""

    name: str
    box: Box
    views: tuple["View", ...]


def views(root: dict[str, Any]) -> list[View]:
    """The views of the chart's concatenation, in order; none for a chart that is not one."""
    top = root.get("items", [])
    return _views_in(top[0], top[0].get("x", 0), top[0].get("y", 0)) if top else []


def around(root: dict[str, Any], x: float, y: float) -> Box | None:
    """The box of the innermost view of the chart's concatenation that holds the point
    ``(x, y)``; ``None`` for a chart that is not a concatenation, or a point outside its views."""
    found: View | None = None
    level: Sequence[View] = views(root)
    while inside := [v for v in level if v.box.contains(x, y)]:
        found, level = inside[0], inside[0].views
    return None if found is None else found.box


def gaps(views: Sequence[View]) -> list[tuple[View, View, float]]:
    """The space between each two neighbouring views of one concatenation, one above the other or
    side by side; none for views laid out in a grid."""
    for across in (False, True):
        ordered = sorted(views, key=lambda v: _start(v.box, across))
        spaces = [
            (a, b, _start(b.box, across) - _end(a.box, across))
            for a, b in zip(ordered, ordered[1:], strict=False)
        ]
        if all(space >= 0 for *_, space in spaces):
            return spaces
    return []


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
            found.append(View(_view_name(name), box, tuple(_views_in(item, ix, iy))))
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


def neighbours(cells: Sequence[Panel]) -> Iterator[tuple[Panel, Panel, bool]]:
    """Each pair of Panels side by side (``True``) or one above the other (``False``), with no
    Panel between them; the left or upper one first."""
    for a, b in combinations(cells, 2):
        for across in (True, False):
            first, second = sorted((a, b), key=lambda p: _start(p.box, across))
            if not _in_line(first.box, second.box, across):
                continue
            if _end(first.box, across) > _start(second.box, across):
                continue
            between = [
                c for c in cells
                if c not in (first, second)
                and _in_line(c.box, first.box, across)
                and _start(c.box, across) >= _end(first.box, across)
                and _end(c.box, across) <= _start(second.box, across)
            ]  # fmt: skip
            if not between:
                yield first, second, across


def misalignment(first: Panel, second: Panel, across: bool) -> float:
    """How far apart the edges are that neighbours should share: tops for Panels side by side,
    where a row is read from, and lefts and rights for Panels one above the other (ADR 0004, as
    amended). Panels side by side of the same height then share their bottoms too."""
    a, b = first.box, second.box
    if across:
        return abs(a.y1 - b.y1)
    return max(abs(a.x1 - b.x1), abs(a.x2 - b.x2))


def gutter(first: Panel, second: Panel, across: bool, pieces: Sequence[Furniture]) -> float:
    """The widest empty band between two neighbouring Panels, once their Furniture is drawn."""
    lo, hi = _end(first.box, across), _start(second.box, across)
    taken = sorted(
        (max(lo, _start(box, across)), min(hi, _end(box, across)))
        for box in (piece.box for piece in pieces)
        if _start(box, across) < hi and _end(box, across) > lo
        and _in_line(box, first.box, across) and _in_line(box, second.box, across)
    )  # fmt: skip
    widest, edge = 0.0, lo
    for start, end in taken:
        widest, edge = max(widest, start - edge), max(edge, end)
    return max(widest, hi - edge)


# The labels that belong to one Panel: its axis labels and its name in a facet.
_PANEL_LABELS = ("axis-label", "header-label")


def inner_spacing(cells: Sequence[Panel], pieces: Sequence[Furniture]) -> float:
    """The widest spacing inside any Panel: between its plot area and its nearest axis labels or
    facet name on one side. Each label belongs to the Panel it sits nearest."""
    nearest: dict[tuple[str, str], float] = {}
    for piece in pieces:
        if piece.role not in _PANEL_LABELS or not cells:
            continue
        box = piece.box
        panel = min(cells, key=lambda p: p.box.distance(box))
        for side, gap in _sides(panel.box, box):
            key = (panel.name, side)
            nearest[key] = min(gap, nearest.get(key, math.inf))
    return max(nearest.values(), default=0.0)


def _sides(plot: Box, box: Box) -> Iterator[tuple[str, float]]:
    # The side of the plot area the box lies alongside, and how far from it; a box off a corner
    # lies alongside no side.
    if _in_line(box, plot, across=False):
        if box.y1 >= plot.y2:
            yield "bottom", box.y1 - plot.y2
        if box.y2 <= plot.y1:
            yield "top", plot.y1 - box.y2
    if _in_line(box, plot, across=True):
        if box.x2 <= plot.x1:
            yield "left", plot.x1 - box.x2
        if box.x1 >= plot.x2:
            yield "right", box.x1 - plot.x2


def _start(box: Box, across: bool) -> float:
    return box.x1 if across else box.y1


def _end(box: Box, across: bool) -> float:
    return box.x2 if across else box.y2


def _in_line(a: Box, b: Box, across: bool) -> bool:
    # Side by side means overlapping vertically; one above the other, horizontally.
    if across:
        return a.y1 < b.y2 and b.y1 < a.y2
    return a.x1 < b.x2 and b.x1 < a.x2


def _contains(outer: Box, inner: Box) -> bool:
    return (
        outer.x1 <= inner.x1 and outer.y1 <= inner.y1
        and outer.x2 >= inner.x2 and outer.y2 >= inner.y2
    )  # fmt: skip


def scene(spec: dict[str, Any]) -> dict[str, Any]:
    """The Vega scenegraph of a Vega-Lite spec, drawn with every ``aria`` setting removed.

    Marks are told apart through the descriptions Vega-Lite writes for screen readers, which
    ``aria: false`` turns off; the layout does not change.
    """
    return scene_and_width(spec)[0]


def scene_and_width(spec: dict[str, Any]) -> tuple[dict[str, Any], float]:
    """The scenegraph of a Vega-Lite spec, as ``scene`` draws it, and the width in px of the
    whole drawing, axes, legends, titles and padding included."""
    result = vl_convert.vegalite_to_scenegraph(_without_aria(spec))
    root: dict[str, Any] = result["scenegraph"]
    return root, float(result["width"])


FIT = {"type": "fit-x", "contains": "padding"}
"""The ``autosize`` that fits a chart's whole width, axes, legends, titles and padding included,
inside its container. Vega-Lite asks for it on its own only for a single view or layer; a stack of
views fits when its Spec asks for it, since its parts share one width. Views side by side do not:
asked to fit, they are drawn 0px wide (ADR 0013)."""

DEFAULT_WIDTH = 600
"""The width, in px, a container-width chart is drawn at when no other is given: gestalt's own
choice, a common width for a chart in a page of text."""


class ValueColor(NamedTuple):
    """One drawn item of a mark that colors by a field: the field's title, the item's value of
    it, and the color the item is drawn in."""

    field: str
    value: str
    color: str


def value_colors(spec: dict[str, Any], root: dict[str, Any]) -> list[ValueColor]:
    """The color of every item drawn by a line, bar, point or rule whose color encodes a field.

    Which field a mark colors by comes from the spec, matched to the drawing by the names
    Vega-Lite gives marks (``concat_1_layer_0_marks``). Colors are read from the drawing, so a
    scale the parts of a composition share is measured as drawn. Text is left out: a label takes
    its line's hue at text contrast on purpose (ADR 0005).
    """
    by_mark = _color_fields(spec, "", {})
    found = []
    for mark, _, _ in _marks(root):
        title = by_mark.get(str(mark.get("name", "")))
        if title is None or mark.get("role") != "mark":
            continue
        for item in mark.get("items", []):
            value, color = _fields(item).get(title), _drawn_color(item)
            if value is not None and color is not None:
                found.append(ValueColor(title, value, color))
    return found


def _color_fields(spec: dict[str, Any], prefix: str, encoding: dict[str, Any]) -> dict[str, str]:
    """The title of the field each mark's color encodes, keyed by the mark's Vega name. A layer
    passes its encoding down to the views in it."""
    shared = {**encoding, **spec.get("encoding", {})}
    if "layer" in spec:
        return {
            name: title
            for i, view in enumerate(spec["layer"])
            for name, title in _color_fields(view, f"{prefix}layer_{i}_", shared).items()
        }
    for key in ("vconcat", "hconcat", "concat"):
        if key in spec:
            return {
                name: title
                for i, view in enumerate(spec[key])
                for name, title in _color_fields(view, f"{prefix}concat_{i}_", {}).items()
            }
    mark = spec.get("mark")
    kind = mark.get("type") if isinstance(mark, dict) else mark
    color = shared.get("color")
    if kind == "text" or not isinstance(color, dict) or "field" not in color:
        return {}
    title = color.get("title")
    return {f"{prefix}marks": str(title if isinstance(title, str) else color["field"])}


def _drawn_color(item: dict[str, Any]) -> str | None:
    """The color an item shows: its fill, or its stroke when it is drawn as an outline."""
    fill = item.get("fill")
    if isinstance(fill, str) and fill not in ("transparent", "none"):
        return fill
    stroke = item.get("stroke")
    return stroke if isinstance(stroke, str) else None


class Ranged(NamedTuple):
    """The range one view of a concatenation draws a channel over: the view, named by where it
    sits (``view 2.1``), its place in Vega-Lite's names (``concat_1_concat_0_``), the channel,
    and the ends of its scale's domain, dates in ms."""

    view: str
    prefix: str
    channel: Literal["x", "y"]
    domain: tuple[float, float]


def shared_ranges(spec: dict[str, Any]) -> list[list[Ranged]]:
    """The views of the chart's concatenation that should draw a channel over one range: views of
    the same chart, the same marks other than text on the same x and y fields, unless a
    concatenation they sit in resolves the channel's scale as independent in its Spec, as a
    bullet graph does for its rows. Each group holds two or more views, on a continuous scale: a
    range of numbers or dates."""
    if not any(key in spec for key in _CONCATS):
        return []
    domains = _domains(spec)
    groups: dict[tuple[str, _Drawing], list[Ranged]] = {}
    for prefix, leaf, independent in _leaves(spec, "", frozenset()):
        for channel in ("x", "y"):
            names = [name for name in _scale_names(prefix, channel) if name in domains]
            if names and channel not in independent:
                ranged = Ranged(_view_name(prefix), prefix, channel, domains[names[0]])
                groups.setdefault((channel, _drawing(leaf, {})), []).append(ranged)
    return [group for group in groups.values() if len(group) > 1]


_CONCATS = ("vconcat", "hconcat", "concat")
"""The properties that hold the views of a concatenation."""


def _leaves(
    spec: dict[str, Any], prefix: str, independent: frozenset[str]
) -> Iterator[tuple[str, dict[str, Any], frozenset[str]]]:
    """Each view that is not itself a concatenation, with its place in Vega-Lite's names and the
    channels a concatenation it sits in resolves as independent."""
    for key in _CONCATS:
        if key in spec:
            scales = spec.get("resolve", {}).get("scale", {})
            held = independent | {c for c, how in scales.items() if how == "independent"}
            for i, child in enumerate(spec[key]):
                yield from _leaves(child, f"{prefix}concat_{i}_", held)
            return
    yield prefix, spec, independent


class _Drawing(NamedTuple):
    """What a view draws, to tell one chart from another: its marks, and the fields on its x
    and y as ``(channel, field)``."""

    marks: frozenset[str]
    fields: frozenset[tuple[str, str]]


def _drawing(spec: dict[str, Any], encoding: dict[str, Any]) -> _Drawing:
    """What ``spec`` draws, each layer taking its parent's encoding. Text is left out: one line
    chart names its lines at their ends and another in a legend, and they are still one chart."""
    shared = {**encoding, **spec.get("encoding", {})}
    marks: set[str] = set()
    fields: set[tuple[str, str]] = set()
    mark = spec.get("mark")
    kind = mark if isinstance(mark, str) else str(mark.get("type")) if mark else None
    if kind is not None and kind != "text":
        marks.add(kind)
        fields |= {
            (c, str(shared[c]["field"]))
            for c in ("x", "y")
            if isinstance(shared.get(c), dict) and "field" in shared[c]
        }
    for child in [*spec.get("layer", []), *([spec["spec"]] if "spec" in spec else [])]:
        drawn = _drawing(child, shared)
        marks |= drawn.marks
        fields |= drawn.fields
    return _Drawing(frozenset(marks), frozenset(fields))


def _scale_names(prefix: str, channel: str) -> list[str]:
    """The names of the scales a view at ``prefix`` may draw ``channel`` with, its own first,
    then each concatenation's it sits in that shares it."""
    steps = re.findall(r"concat_\d+_", prefix)
    return ["".join(steps[:k]) + channel for k in range(len(steps), -1, -1)]


def _view_name(name: str) -> str:
    """A view's name by where it sits, ``view 2.1``, from its Vega-Lite name, such as
    ``concat_1_concat_0_group``."""
    return "view " + ".".join(str(int(i) + 1) for i in re.findall(r"concat_(\d+)", name))


_CONTINUOUS = frozenset({"linear", "log", "pow", "sqrt", "symlog", "time", "utc"})
"""Vega's scale types that map a range of numbers or dates, not a set of names."""


def _domains(spec: dict[str, Any]) -> dict[str, tuple[float, float]]:
    """The ends of each continuous scale's domain as Vega computes it from the data, by the
    scale's name: Vega draws each as a text item, since a scenegraph holds no scales. A scale's
    padding is left out: Vega widens a domain by a number of px, which spans more of the data on
    a shorter plot, so two plots of one range would measure apart by their sizes alone."""
    vega = vl_convert.vegalite_to_vega(_without_aria(spec))
    scales = [s for s in vega.get("scales", []) if s.get("type", "linear") in _CONTINUOUS]
    for scale in scales:
        scale.pop("padding", None)
    names = [scale["name"] for scale in scales]
    vega["marks"] = [
        *vega.get("marks", []),
        *(
            {
                "type": "text",
                "name": f"gestalt_domain_{name}",
                "encode": {
                    "enter": {
                        "text": {
                            "signal": f"(+domain('{name}')[0]) + '|' + (+peek(domain('{name}')))"
                        }
                    }
                },
            }
            for name in names
        ),
    ]
    found: dict[str, tuple[float, float]] = {}
    for mark, _, _ in _marks(vl_convert.vega_to_scenegraph(vega)["scenegraph"]):
        name = str(mark.get("name", ""))
        if name.startswith("gestalt_domain_") and mark.get("items"):
            low, high = str(mark["items"][0].get("text", "")).split("|")
            found[name.removeprefix("gestalt_domain_")] = (float(low), float(high))
    return found


def legends(root: dict[str, Any]) -> list[list[LegendEntry]]:
    """Each legend's entries, in the legend's own order. Vega fills a legend down each column in
    turn, so its order is column by column: top to bottom in one column, left to right in one
    row."""
    found = []
    for mark, x, y in _marks(root):
        if mark.get("role") != "legend" or mark.get("marktype") != "group":
            continue
        for legend in mark.get("items", []):
            lx, ly = x + legend.get("x", 0), y + legend.get("y", 0)
            entries = [
                LegendEntry(str(item["text"]), mx + item.get("x", 0), my + item.get("y", 0))
                for child in legend.get("items", [])
                for inner, mx, my in _marks(child, lx, ly)
                if inner.get("role") == "legend-label"
                for item in inner.get("items", [])
                if item.get("text") is not None
            ]
            found.append(sorted(entries, key=lambda e: (round(e.x), e.y)))
    return found


def end_heights(lines: Sequence[Shape], names: Sequence[str]) -> dict[str, float] | None:
    """How high each named line ends, as its y (smaller is higher), when ``names`` name the
    lines one to one: each is the value, on one field, of exactly one series. ``None`` when no
    field does, as for a legend of groups that each hold several lines."""
    for field in sorted({key for line in lines for key in line.identity}):
        named: dict[str, list[Shape]] = {}
        for line in lines:
            if line.identity.get(field) in names:
                named.setdefault(line.identity[field], []).append(line)
        one_each = all(
            len({tuple(sorted(line.identity.items())) for line in group}) == 1
            for group in named.values()
        )
        if set(named) == set(names) and one_each:
            return {name: min(line.end[1] for line in group) for name, group in named.items()}
    return None


def plot_area(root: dict[str, Any]) -> Box:
    """The plot area of a chart drawn in one view."""
    view = root["items"][0]
    x, y = view.get("x", 0), view.get("y", 0)
    return Box(x, y, x + view.get("width", 0), y + view.get("height", 0))


def plot_size(spec: dict[str, Any], width: int) -> tuple[float, float]:
    """The width and height in px of the plot area of a chart drawn in one view, in a container
    ``width`` px wide."""
    plot = plot_area(scene(fitted(spec, width)))
    return plot.x2 - plot.x1, plot.y2 - plot.y1


def banked_ratio(lines: Sequence[Line]) -> float | None:
    """The width:height that arc-length banking gives ``lines``, each a sequence of (x, y)
    points in data units, or ``None`` if they have no slopes to bank: no segment, or every point
    at one x or one y.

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
    """The nondecreasing sequence nearest ``values`` in total absolute distance: pool adjacent
    violators, each pool taking the median of its values (Robertson, Wright & Dykstra, *Order
    Restricted Statistical Inference*, 1988, on isotonic regression under absolute error)."""
    pools: list[list[float]] = []
    for value in values:
        pools.append([value])
        while len(pools) > 1 and _median(pools[-2]) > _median(pools[-1]):
            last = pools.pop()
            pools[-1] = pools[-1] + last
    return [_median(pool) for pool in pools for _ in pool]


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def fills_container(spec: Any) -> bool:
    """Whether the chart, or any view in it, takes its width from its container."""
    if isinstance(spec, dict):
        return spec.get("width") == "container" or any(fills_container(v) for v in spec.values())
    if isinstance(spec, list):
        return any(fills_container(v) for v in spec)
    return False


def facets(spec: Any) -> list[dict[str, Any]]:
    """Every faceted chart in a spec: one with a ``facet``, or a ``row``, ``column`` or ``facet``
    encoding, wherever it is composed."""
    if isinstance(spec, list):
        return [f for item in spec for f in facets(item)]
    if not isinstance(spec, dict):
        return []
    encoding = spec.get("encoding", {})
    faceted = "facet" in spec or any(c in encoding for c in ("row", "column", "facet"))
    parts = [spec[k] for k in ("spec", "layer", "concat", "hconcat", "vconcat") if k in spec]
    return ([spec] if faceted else []) + facets(parts)


def at_width(spec: Any, width: int) -> Any:
    """``spec`` with every width taken from the container set to ``width`` px."""
    if isinstance(spec, dict):
        return {
            k: width if k == "width" and v == "container" else at_width(v, width)
            for k, v in spec.items()
        }
    if isinstance(spec, list):
        return [at_width(v, width) for v in spec]
    return spec


def fitted(spec: dict[str, Any], width: int) -> dict[str, Any]:
    """``spec`` drawn in a container ``width`` px wide, as a page draws it: every width taken from
    the container set to ``width``, and a single view or layer with no ``autosize`` of its own
    fitted whole inside it, as Vega-Lite fits one by default. A stack of views fits only if its
    Spec asks to (``FIT``)."""
    fits = spec.get("width") == "container" and "autosize" not in spec
    sized = at_width(spec, width)
    return {"autosize": dict(FIT), **sized} if fits else sized


def background(spec: dict[str, Any]) -> str:
    """The color a chart is drawn on: its own background, its config's, or Vega's white."""
    return str(spec.get("background", spec.get("config", {}).get("background", "white")))


class DrawnLine(NamedTuple):
    """One series' line as Vega drew it: the layer it is in (0 for an unlayered chart), the
    series' value, and its stroke color."""

    layer: int
    series: str
    color: str


def drawn_lines(root: dict[str, Any], titles: Collection[str]) -> list[DrawnLine]:
    """Every line in the scenegraph whose series is one of the fields ``titles`` (as titled in
    the descriptions), in drawing order."""
    found = []
    for mark, _, _ in _marks(root):
        items = mark.get("items", [])
        if mark.get("marktype") != "line" or mark.get("role") != "mark" or not items:
            continue
        name = series_of(_fields(items[0]), titles)
        if name is not None and "stroke" in items[0]:
            layer = re.match(r"layer_(\d+)_", str(mark.get("name", "")))
            found.append(DrawnLine(int(layer[1]) if layer else 0, name, str(items[0]["stroke"])))
    return found


def series_of(fields: Fields, titles: Collection[str]) -> str | None:
    """The value of the first of ``titles`` that ``fields`` holds."""
    return next((fields[t] for t in titles if t in fields), None)


def _without_aria(spec: Any) -> Any:
    if isinstance(spec, dict):
        return {k: _without_aria(v) for k, v in spec.items() if k != "aria"}
    if isinstance(spec, list):
        return [_without_aria(v) for v in spec]
    return spec


def labels(root: dict[str, Any]) -> list[Label]:
    """Every visible text mark in the scenegraph, in drawing order."""
    return [
        Label(_text(item), _place(item, x, y), _fields(item), *_paint(item))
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


FRAME = "gestalt_range_frame"
"""The name of the rules that draw a range frame, followed by ``_x`` or ``_y`` (ADR 0009)."""


def frame_name(axis: Literal["x", "y"], suffix: str = "") -> str:
    """The name of a range frame's rules along ``axis``; ``suffix`` tells apart the frames of
    several panels, since Vega-Lite draws marks of one name as one."""
    return f"{FRAME}_{axis}{suffix}"


def frame_axis(name: str) -> Literal["x", "y"] | None:
    """The axis a mark named ``name`` frames, or ``None`` if it is no range frame. Vega-Lite adds
    ``_marks`` to a mark's name."""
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
    """Each range frame the chart draws, with the extent along its axis of the data marks in
    its own Panel: the centres of points, the vertices of lines and the edges of bars."""
    panels: dict[tuple[float, float], list[dict[str, Any]]] = {}
    for mark, x, y in _marks(root):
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
        return Shape(kind, (segment,), (), (_fields(item),))
    if kind == "point":
        half = math.sqrt(item.get("size", 64)) / 2  # Vega's symbol size is its area in px²
        box = Box(ix - half, iy - half, ix + half, iy + half)
    else:
        w, h = item.get("width", 0), item.get("height", 0)
        box = Box(min(ix, ix + w), min(iy, iy + h), max(ix, ix + w), max(iy, iy + h))
    return Shape(kind, (), (box,), (_fields(item),))


def _paint(item: dict[str, Any]) -> tuple[str, float]:
    return str(item.get("fill", "#000000")), item.get("opacity", 1) * item.get("fillOpacity", 1)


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
