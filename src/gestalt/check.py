"""Check a palette against the color rules (ADR 0001) or a chart against the layout rules (0004)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Literal

import altair as alt
from coloraide import Color

from gestalt import layout
from gestalt.palettes import BACKGROUND_COLORS, Kind, Palette

Vision = Literal["protan", "deutan", "tritan"]
Rule = Literal[
    "contrast",
    "color-blind separation",
    "lightness order",
    "arm balance",
    "overlap",
    "label proximity",
]

MIN_CONTRAST = 3.0  # WCAG 2.1, success criterion 1.4.11 (non-text contrast)
MIN_SEPARATION = 10.0  # CIEDE2000 ΔE between categorical colors and diverging ends (ADR 0001)
MIN_PROXIMITY = 1.5  # times nearer its own mark than any other: Gestalt proximity (ADR 0004)
MAX_ARM_IMBALANCE = 5.0  # CIELAB L* between mirrored stops of a diverging ramp (ADR 0001)

# Machado, Oliveira & Fernandes (2009) for red-green deficiencies; Brettel, Viénot & Mollon (1997)
# for tritanopia, which Machado's model handles less well. Full severity.
_SIMULATION: dict[Vision, str] = {"protan": "machado", "deutan": "machado", "tritan": "brettel"}


@dataclass(frozen=True)
class Problem:
    """One rule a palette or chart breaks: what is involved, the measured value and the threshold.

    A palette problem names its ``colors``; ``vision`` names the simulated color-vision deficiency
    for a color-blind separation problem. A layout problem names its ``items`` (such as
    ``"label 'East'"``) and the container ``width`` it was measured at, or ``None`` for a chart of
    fixed size; its ``colors`` are empty.
    """

    rule: Rule
    colors: tuple[str, ...]
    measured: float
    threshold: float
    vision: Vision | None = None
    items: tuple[str, ...] = ()
    width: int | None = None


def check(subject: Palette | alt.TopLevelMixin, widths: int | Sequence[int] = 600) -> list[Problem]:
    """Return every rule the palette or chart breaks; an empty list means it passes.

    A chart is drawn by Vega (through vl-convert) and measured. One whose top-level width is
    ``"container"`` is drawn at each of ``widths`` px; any other chart at its own size. The 600px
    default is gestalt's own choice, a common width for a chart in a page of text.
    """
    if isinstance(subject, Palette):
        return _RULES[subject.kind](subject)
    spec = subject.to_dict()
    if spec.get("width") != "container":
        return _layout(spec, None)
    sizes = [widths] if isinstance(widths, int) else list(widths)
    return [problem for width in sizes for problem in _layout({**spec, "width": width}, width)]


def _layout(spec: dict[str, Any], width: int | None) -> list[Problem]:
    """The layout rules one drawing of the chart breaks.

    Overlap: no text label may cover another label, or a data mark other than the one it names, a
    principle of name placement from Imhof, "Positioning names on maps" (1975), via Christensen,
    Marks & Shieber, "An empirical study of algorithms for point-feature label placement" (1995).

    Label proximity: a label must sit at least 1.5 times nearer the mark it names than any other
    mark, or the reader groups it with the wrong one. Grouping follows the ratio of competing
    distances, and past about 1.5 it almost never goes to the farther one: Kubovy, Holcombe &
    Wagemans, "On the lawfulness of grouping by proximity" (1998), via Wagemans et al., "A
    century of Gestalt psychology in visual perception" (2012). The ratio was measured on dot
    lattices; applying it to labels is gestalt's extrapolation (ADR 0004).
    """
    root = layout.scene(spec)
    found, marks = layout.labels(root), layout.shapes(root)
    problems = [
        Problem("overlap", (), _px(depth), 0, items=(a.name, b.name), width=width)
        for a, b, depth in layout.overlaps(found)
    ]
    for label in found:
        own = [m for m in marks if m.names(label)]
        others = [m for m in marks if not m.names(label)]
        if not own:
            continue  # a label that names no mark, such as a note, is held only to overlap
        for mark in others:
            if (covered := mark.covers(label.box)) > 0:
                items = (label.name, mark.name)
                problems.append(Problem("overlap", (), _px(covered), 0, items=items, width=width))
        nearest = min(own, key=lambda m: m.distance(label.box)).distance(label.box)
        rival = min(others, key=lambda m: m.distance(label.box), default=None)
        if rival is None or nearest == 0 or (gap := rival.distance(label.box)) == 0:
            continue  # touching its own mark always passes; touching another is an overlap
        if gap < MIN_PROXIMITY * nearest:
            ratio = round(gap / nearest, 2)
            items = (label.name, rival.name)
            problems.append(
                Problem("label proximity", (), ratio, MIN_PROXIMITY, items=items, width=width)
            )
    return problems


def _px(value: float) -> float:
    return float(round(value, 1))


def _categorical(palette: Palette) -> list[Problem]:
    return _contrast(palette) + _separation(palette.colors)


def _sequential(palette: Palette) -> list[Problem]:
    # A ramp's low end sits near the background on purpose, so ramps are held to lightness order
    # instead of contrast; lightness survives every color-vision deficiency (ADR 0001).
    return _lightness_order(palette, middle=0)


def _diverging(palette: Palette) -> list[Problem]:
    colors = palette.colors
    middle = len(colors) // 2  # Palette guarantees an odd number of stops
    return (
        _lightness_order(palette, middle)
        + _arm_balance(colors, middle)
        + _separation((colors[0], colors[-1]))
    )


_RULES: dict[Kind, Callable[[Palette], list[Problem]]] = {
    "categorical": _categorical,
    "sequential": _sequential,
    "diverging": _diverging,
}


def _contrast(palette: Palette) -> list[Problem]:
    background = Color(BACKGROUND_COLORS[palette.background])
    problems = []
    for color in palette.colors:
        ratio = Color(color).contrast(background, method="wcag21")
        if ratio < MIN_CONTRAST:
            problems.append(Problem("contrast", (color,), ratio, MIN_CONTRAST))
    return problems


def _separation(colors: tuple[str, ...]) -> list[Problem]:
    """Every pair of colors must stay apart under each simulated color-vision deficiency."""
    problems = []
    for vision, method in _SIMULATION.items():
        simulated = {c: Color(c).filter(vision, method=method) for c in colors}
        for a, b in combinations(colors, 2):
            delta = simulated[a].delta_e(simulated[b], method="2000")
            if delta < MIN_SEPARATION:
                problems.append(
                    Problem("color-blind separation", (a, b), delta, MIN_SEPARATION, vision)
                )
    return problems


def _lightness_order(palette: Palette, middle: int) -> list[Problem]:
    """Walking outward from ``middle``, each stop must sit strictly farther in lightness from the
    background than the one before it. This also makes ``middle`` the stop nearest the
    background."""
    background = _lightness(BACKGROUND_COLORS[palette.background])
    distance = [abs(_lightness(c) - background) for c in palette.colors]
    problems = []
    for i in range(1, len(distance)):
        inner, outer = (i, i - 1) if i <= middle else (i - 1, i)
        step = distance[outer] - distance[inner]
        if step <= 0:
            pair = (palette.colors[inner], palette.colors[outer])
            problems.append(Problem("lightness order", pair, step, 0.0))
    return problems


def _arm_balance(colors: tuple[str, ...], middle: int) -> list[Problem]:
    """Mirrored stops of a diverging ramp's two arms must match in lightness."""
    problems = []
    for k in range(1, middle + 1):
        left, right = colors[middle - k], colors[middle + k]
        gap = abs(_lightness(left) - _lightness(right))
        if gap > MAX_ARM_IMBALANCE:
            problems.append(Problem("arm balance", (left, right), gap, MAX_ARM_IMBALANCE))
    return problems


def _lightness(color: str) -> float:
    return float(Color(color).convert("lab")["lightness"])
