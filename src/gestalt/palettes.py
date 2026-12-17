"""Palettes: ordered colors for one kind of encoding on one background (ADR 0001, ADR 0002)."""

from dataclasses import dataclass
from typing import Literal

import altair as alt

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

    def scale(self) -> alt.Scale:
        """An Altair scale whose range is this palette's colors (ADR 0002)."""
        return alt.Scale(range=list(self.colors))


CONTEXT_GRAY = "#8c8c8c"
"""The gray for everything not in focus: axes, labels and de-emphasized data (Few, *Show Me the
Numbers*). It reaches 3.4:1 on light and 5.0:1 on dark (ADR 0001)."""

_OKABE_ITO = (
    "Okabe & Ito (2008), Color Universal Design: "
    "How to make figures and presentations that are friendly to Colorblind people"
)


def categorical() -> Palette:
    """The categorical palette for the light background.

    From Okabe & Ito (2008), *Color Universal Design*: the five colors that reach 3:1
    contrast on white. Orange, sky blue and yellow fall to 1.3–2.3:1 and are left out (ADR 0001).
    """
    return Palette(
        name="okabe-ito-light",
        kind="categorical",
        colors=("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#000000"),
        background="light",
        source=_OKABE_ITO,
    )


def highlight() -> str:
    """The color for the data in focus: the first categorical color.

    Few, *Now You See It* (2009): draw the data that matters in one strong color and the rest
    in context gray, so it stands out preattentively (Ware, *Information Visualization*).
    """
    return categorical().colors[0]
