"""Check a palette against the color rules of ADR 0001."""

from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

from coloraide import Color

from gestalt.palettes import BACKGROUND_COLORS, Kind, Palette

Vision = Literal["protan", "deutan", "tritan"]
Rule = Literal["contrast", "color-blind separation", "lightness order", "arm balance"]

MIN_CONTRAST = 3.0  # WCAG 2.1, success criterion 1.4.11 (non-text contrast)
MIN_SEPARATION = 10.0  # CIEDE2000 ΔE between categorical colors and diverging ends (ADR 0001)
MAX_ARM_IMBALANCE = 5.0  # CIELAB L* between mirrored stops of a diverging ramp (ADR 0001)

# Machado, Oliveira & Fernandes (2009) for red-green deficiencies; Brettel, Viénot & Mollon (1997)
# for tritanopia, which Machado's model handles less well. Full severity.
_SIMULATION: dict[Vision, str] = {"protan": "machado", "deutan": "machado", "tritan": "brettel"}


@dataclass(frozen=True)
class Problem:
    """One rule a palette breaks, with the colors involved, the measured value and the threshold.

    ``vision`` names the simulated color-vision deficiency for a color-blind separation problem.
    """

    rule: Rule
    colors: tuple[str, ...]
    measured: float
    threshold: float
    vision: Vision | None = None


def check(palette: Palette) -> list[Problem]:
    """Return every rule the palette breaks; an empty list means it passes."""
    return _RULES[palette.kind](palette)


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
