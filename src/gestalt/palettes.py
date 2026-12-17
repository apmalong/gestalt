"""Palettes: ordered colors for one kind of encoding on one background (ADR 0001, ADR 0002)."""

from dataclasses import dataclass
from typing import Literal

Kind = Literal["categorical", "sequential", "diverging"]
Background = Literal["light", "dark"]

BACKGROUND_COLORS: dict[Background, str] = {"light": "#ffffff", "dark": "#1e1e1e"}


@dataclass(frozen=True)
class Palette:
    """An ordered set of colors for one kind of encoding on one background, with its source."""

    name: str
    kind: Kind
    colors: tuple[str, ...]
    background: Background
    source: str


CONTEXT_GRAY = "#8c8c8c"
"""The gray for everything not in focus: axes, labels and de-emphasized data (Few, *Show Me the
Numbers*). It reaches 3.4:1 on light and 5.0:1 on dark (ADR 0001)."""

_OKABE_ITO = "Okabe & Ito (2008), Color Universal Design"


def categorical() -> Palette:
    """The categorical palette for the light background.

    The five Okabe–Ito colors that reach 3:1 contrast on white; orange, sky blue and yellow fall
    to 1.3–2.3:1 and are left out (ADR 0001).
    """
    return Palette(
        name="okabe-ito-light",
        kind="categorical",
        colors=("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#000000"),
        background="light",
        source=_OKABE_ITO,
    )


def highlight() -> str:
    """The color for the data in focus: the first categorical color."""
    return categorical().colors[0]
