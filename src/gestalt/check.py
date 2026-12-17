"""Check a palette against the color rules of ADR 0001."""

from dataclasses import dataclass
from itertools import combinations
from typing import Literal

from coloraide import Color

from gestalt.palettes import BACKGROUND_COLORS, Palette

Vision = Literal["protan", "deutan", "tritan"]
Rule = Literal["contrast", "color-blind separation"]

MIN_CONTRAST = 3.0  # WCAG 2.1, success criterion 1.4.11 (non-text contrast)
MIN_SEPARATION = 10.0  # CIEDE2000 ΔE between categorical colors (ADR 0001)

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
    problems = _contrast(palette)
    if palette.kind == "categorical":  # ramps are held to lightness order instead (ADR 0001)
        problems += _separation(palette)
    return problems


def _contrast(palette: Palette) -> list[Problem]:
    background = Color(BACKGROUND_COLORS[palette.background])
    problems = []
    for color in palette.colors:
        ratio = Color(color).contrast(background, method="wcag21")
        if ratio < MIN_CONTRAST:
            problems.append(Problem("contrast", (color,), ratio, MIN_CONTRAST))
    return problems


def _separation(palette: Palette) -> list[Problem]:
    problems = []
    for vision, method in _SIMULATION.items():
        simulated = {c: Color(c).filter(vision, method=method) for c in palette.colors}
        for a, b in combinations(palette.colors, 2):
            delta = simulated[a].delta_e(simulated[b], method="2000")
            if delta < MIN_SEPARATION:
                problems.append(
                    Problem("color-blind separation", (a, b), delta, MIN_SEPARATION, vision)
                )
    return problems
