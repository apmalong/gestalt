"""Check a palette against the color rules of ADR 0001."""

from dataclasses import dataclass
from itertools import combinations
from typing import Literal

from coloraide import Color

from gestalt.palettes import BACKGROUND_COLORS, Palette

Vision = Literal["protan", "deutan", "tritan"]
Rule = Literal[
    "contrast", "color-blind separation", "sequential order", "diverging order", "arm balance"
]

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
    if palette.kind == "categorical":
        return _contrast(palette) + _separation(palette)
    # A ramp's low end sits near the background on purpose, so ramps are held to lightness order
    # instead of contrast; lightness survives every color-vision deficiency (ADR 0001).
    if palette.kind == "sequential":
        return _sequential_order(palette)
    return _diverging(palette)


def _contrast(palette: Palette) -> list[Problem]:
    background = Color(BACKGROUND_COLORS[palette.background])
    problems = []
    for color in palette.colors:
        ratio = Color(color).contrast(background, method="wcag21")
        if ratio < MIN_CONTRAST:
            problems.append(Problem("contrast", (color,), ratio, MIN_CONTRAST))
    return problems


def _separation(palette: Palette, colors: tuple[str, ...] | None = None) -> list[Problem]:
    """Every pair of ``colors`` (default: the whole palette) must stay apart under simulation."""
    colors = palette.colors if colors is None else colors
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


def _distance_from_background(palette: Palette) -> list[float]:
    """Each stop's CIELAB lightness distance from the background's lightness."""
    background = _lightness(BACKGROUND_COLORS[palette.background])
    return [abs(_lightness(c) - background) for c in palette.colors]


def _lightness(color: str) -> float:
    return float(Color(color).convert("lab")["lightness"])


def _sequential_order(palette: Palette) -> list[Problem]:
    """Each stop must sit strictly farther in lightness from the background than the one before."""
    distance = _distance_from_background(palette)
    problems = []
    for i in range(1, len(distance)):
        step = distance[i] - distance[i - 1]
        if step <= 0:
            pair = (palette.colors[i - 1], palette.colors[i])
            problems.append(Problem("sequential order", pair, step, 0.0))
    return problems


def _diverging(palette: Palette) -> list[Problem]:
    """A diverging ramp (odd number of stops) moves away from the background on both sides of its
    middle, with arms of matched lightness and ends that stay apart under color blindness."""
    colors = palette.colors
    distance = _distance_from_background(palette)
    middle = len(colors) // 2
    problems = []
    # Walking outward from the middle, each stop must sit strictly farther from the background;
    # this also makes the middle the stop nearest the background.
    for i in range(1, len(colors)):
        inner, outer = (i, i - 1) if i <= middle else (i - 1, i)
        step = distance[outer] - distance[inner]
        if step <= 0:
            problems.append(Problem("diverging order", (colors[inner], colors[outer]), step, 0.0))
    for k in range(1, middle + 1):
        left, right = middle - k, middle + k
        gap = abs(_lightness(colors[left]) - _lightness(colors[right]))
        if gap > MAX_ARM_IMBALANCE:
            problems.append(
                Problem("arm balance", (colors[left], colors[right]), gap, MAX_ARM_IMBALANCE)
            )
    return problems + _separation(palette, (colors[0], colors[-1]))
