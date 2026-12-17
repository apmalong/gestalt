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

    def __post_init__(self) -> None:
        if self.kind == "diverging" and len(self.colors) % 2 == 0:
            raise ValueError(
                f"A diverging palette needs an odd number of colors, so one sits at its middle; "
                f"{self.name!r} has {len(self.colors)}."
            )

    def scale(self) -> alt.Scale:
        """An Altair scale whose range is this palette's colors (ADR 0002).

        A ramp blends between its stops in CIELAB, so steps of equal value look like steps of
        equal color difference, with no detour through other hues (Moreland (2009), "Diverging
        Color Maps for Scientific Visualization": interpolate in a perceptual space, not RGB).
        """
        if self.kind == "categorical":
            return alt.Scale(range=list(self.colors))
        return alt.Scale(range=list(self.colors), interpolate="lab")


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


def sequential() -> Palette:
    """The sequential ramp for the light background: viridis, from yellow near white to purple.

    van der Walt & Smith (2015), viridis for matplotlib (CC0): perceptually uniform and readable
    under color blindness. Nine evenly spaced samples, reversed so low values sit near the
    background (ADR 0001).
    """
    return Palette(
        name="viridis-light",
        kind="sequential",
        colors=(
            "#fde725",
            "#addc30",
            "#5ec962",
            "#28ae80",
            "#21918c",
            "#2c728e",
            "#3b528b",
            "#472d7b",
            "#440154",
        ),  # fmt: skip
        background="light",
        source="van der Walt & Smith (2015), viridis colormap for matplotlib (CC0)",
    )


def diverging() -> Palette:
    """The diverging ramp for the light background: ColorBrewer RdBu, 11 classes.

    Brewer, Hatchard & Harrower (2003), ColorBrewer (Apache-2.0; see THIRD_PARTY_NOTICES.md).
    Red and blue arms of matched lightness around a near-white middle; red against blue stays
    apart under every color-vision deficiency (ADR 0001).
    """
    return Palette(
        name="rdbu-light",
        kind="diverging",
        colors=(
            "#67001f",
            "#b2182b",
            "#d6604d",
            "#f4a582",
            "#fddbc7",
            "#f7f7f7",
            "#d1e5f0",
            "#92c5de",
            "#4393c3",
            "#2166ac",
            "#053061",
        ),  # fmt: skip
        background="light",
        source="Brewer, Hatchard & Harrower (2003), ColorBrewer RdBu (Apache-2.0)",
    )
