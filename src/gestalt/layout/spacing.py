"""Measure the room between the things a chart draws: views, Panels, labels and marks."""

import math
from collections.abc import Iterator, Sequence
from itertools import combinations

from gestalt.layout.geometry import Box, far_edge, in_line, near_edge
from gestalt.layout.scenegraph import Furniture, Label, Panel, Shape, View


def gaps(views: Sequence[View]) -> list[tuple[View, View, float]]:
    """The space between each two neighbouring views of one concatenation.

    The two sit one above the other or side by side; there is none for views laid out in a grid.
    """
    for across in (False, True):
        ordered = sorted(views, key=lambda v: near_edge(v.box, across))
        spaces = [
            (a, b, near_edge(b.box, across) - far_edge(a.box, across))
            for a, b in zip(ordered, ordered[1:], strict=False)
        ]
        if all(space >= 0 for *_, space in spaces):
            return spaces
    return []


def neighbours(cells: Sequence[Panel]) -> Iterator[tuple[Panel, Panel, bool]]:
    """Each pair of Panels side by side (``True``) or one above the other (``False``).

    They have no Panel between them; the left or upper one first.
    """
    for a, b in combinations(cells, 2):
        for across in (True, False):
            first, second = sorted((a, b), key=lambda p: near_edge(p.box, across))
            if not in_line(first.box, second.box, across):
                continue
            if far_edge(first.box, across) > near_edge(second.box, across):
                continue
            between = [
                c for c in cells
                if c not in (first, second)
                and in_line(c.box, first.box, across)
                and near_edge(c.box, across) >= far_edge(first.box, across)
                and far_edge(c.box, across) <= near_edge(second.box, across)
            ]  # fmt: skip
            if not between:
                yield first, second, across


def misalignment(first: Panel, second: Panel, across: bool) -> float:
    """How far apart the edges are that neighbours should share.

    Those are tops for Panels side by side, where a row is read from, and lefts and rights for
    Panels one above the other (ADR 0004, as amended). Panels side by side of the same height then
    share their bottoms too.
    """
    a, b = first.box, second.box
    if across:
        return abs(a.y1 - b.y1)
    return max(abs(a.x1 - b.x1), abs(a.x2 - b.x2))


def gutter(first: Panel, second: Panel, across: bool, pieces: Sequence[Furniture]) -> float:
    """The widest empty band between two neighbouring Panels, once their Furniture is drawn."""
    lo, hi = far_edge(first.box, across), near_edge(second.box, across)
    taken = sorted(
        (max(lo, near_edge(box, across)), min(hi, far_edge(box, across)))
        for box in (piece.box for piece in pieces)
        if near_edge(box, across) < hi and far_edge(box, across) > lo
        and in_line(box, first.box, across) and in_line(box, second.box, across)
    )  # fmt: skip
    widest, edge = 0.0, lo
    for start, end in taken:
        widest, edge = max(widest, start - edge), max(edge, end)
    return max(widest, hi - edge)


# The labels that belong to one Panel: its axis labels and its name in a facet.
_PANEL_LABELS = ("axis-label", "header-label")


def inner_spacing(cells: Sequence[Panel], pieces: Sequence[Furniture]) -> float:
    """The widest spacing inside any Panel, between its plot area and its nearest labels.

    It is measured on each side of the plot area, to the nearest axis label or facet name there.
    Each label belongs to the Panel it sits nearest.
    """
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
    if in_line(box, plot, across=False):
        if box.y1 >= plot.y2:
            yield "bottom", box.y1 - plot.y2
        if box.y2 <= plot.y1:
            yield "top", plot.y1 - box.y2
    if in_line(box, plot, across=True):
        if box.x2 <= plot.x1:
            yield "left", plot.x1 - box.x2
        if box.x1 >= plot.x2:
            yield "right", box.x1 - plot.x2


def end_heights(lines: Sequence[Shape], names: Sequence[str]) -> dict[str, float] | None:
    """How high each named line ends, as its y, when ``names`` name the lines one to one.

    A smaller y is higher. ``names`` do so when each is the value, on one field, of exactly one
    series. ``None`` when no field does, as for a legend of groups that each hold several lines.
    """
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
    """Each label not ``ratio`` times nearer a mark it names than the nearest it does not.

    Each comes with the nearest mark it does not name and the ratio of the two distances.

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
