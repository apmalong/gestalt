"""Measure a chart's layout: where its labels and marks land once Vega has drawn it (ADR 0004).

Positions come from the Vega scenegraph that vl-convert computes, so no browser is needed. The
scenegraph gives a text item's anchor but not its box, so each distinct label is measured by
Vega itself (``_text_box``), with the fonts vl-convert renders with.
"""

import json
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import combinations
from typing import Any

import vl_convert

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


@dataclass(frozen=True)
class Label:
    """A text mark the chart draws, with the box it covers."""

    text: str
    box: Box

    @property
    def name(self) -> str:
        return f"label '{self.text}'"


def scene(spec: dict[str, Any]) -> dict[str, Any]:
    """The Vega scenegraph of a Vega-Lite spec."""
    result: dict[str, Any] = vl_convert.vegalite_to_scenegraph(spec)["scenegraph"]
    return result


def labels(root: dict[str, Any]) -> list[Label]:
    """Every visible text mark in the scenegraph, in drawing order."""
    return [
        Label(_text(item), _place(item, x, y))
        for mark, x, y in _marks(root)
        if mark.get("marktype") == "text" and mark.get("role") == "mark"
        for item in mark.get("items", [])
        if _text(item) and item.get("opacity", 1) != 0 and item.get("fillOpacity", 1) != 0
    ]


def overlaps(found: Sequence[Label]) -> Iterator[tuple[Label, Label, float]]:
    """Each pair of labels whose boxes intersect, with how far they do."""
    for a, b in combinations(found, 2):
        depth = a.box.overlap(b.box)
        if depth > 0:
            yield a, b, depth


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
