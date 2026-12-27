"""Palettes: ordered colors for one kind of encoding on one background (ADR 0001, ADR 0002)."""

from dataclasses import dataclass
from typing import Literal

import altair as alt

from gestalt.errors import GestaltError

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
        """Refuse a diverging palette that has no color at its middle."""
        if self.kind == "diverging" and len(self.colors) % 2 == 0:
            raise GestaltError(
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


def categorical(dark: bool = False) -> Palette:
    """The categorical palette for the light or dark background.

    From Okabe & Ito (2008), *Color Universal Design*, keeping the colors that pass ADR 0001.
    On light, five colors reach 3:1 contrast on white; orange, sky blue and yellow fall to
    1.3–2.3:1. On dark, six: black fails contrast, and purple sits ΔE 7.9 from orange under
    tritanopia.
    """
    if dark:
        return Palette(
            name="okabe-ito-dark",
            kind="categorical",
            colors=("#E69F00", "#56B4E9", "#009E73", "#F0E442", "#D55E00", "#0072B2"),
            background="dark",
            source=_OKABE_ITO,
        )
    return Palette(
        name="okabe-ito-light",
        kind="categorical",
        colors=("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#000000"),
        background="light",
        source=_OKABE_ITO,
    )


def highlight(dark: bool = False) -> str:
    """The color for the data in focus: the first categorical color.

    Few, *Now You See It* (2009): draw the data that matters in one strong color and the rest
    in context gray, so it stands out preattentively (Ware, *Information Visualization*).
    """
    return categorical(dark).colors[0]


_VIRIDIS = (
    "#440154", "#472d7b", "#3b528b", "#2c728e", "#21918c",
    "#28ae80", "#5ec962", "#addc30", "#fde725",
)  # fmt: skip
_VIRIDIS_SOURCE = "van der Walt & Smith (2015), viridis colormap for matplotlib (CC0)"


def sequential(dark: bool = False) -> Palette:
    """The sequential ramp: viridis, running from near the background to far from it.

    van der Walt & Smith (2015), viridis for matplotlib (CC0): perceptually uniform and readable
    under color blindness. Nine evenly spaced samples, oriented so low values sit near the
    background (ADR 0001): yellow → purple on light, purple → yellow on dark.
    """
    background: Background = "dark" if dark else "light"
    return Palette(
        name=f"viridis-{background}",
        kind="sequential",
        colors=_VIRIDIS if dark else _VIRIDIS[::-1],
        background=background,
        source=_VIRIDIS_SOURCE,
    )


_RDBU_SOURCE = "Brewer, Hatchard & Harrower (2003), ColorBrewer RdBu (Apache-2.0)"


def diverging(dark: bool = False) -> Palette:
    """The diverging ramp, with its middle nearest the background.

    On light: Brewer, Hatchard & Harrower (2003), ColorBrewer RdBu, 11 classes (Apache-2.0; see
    THIRD_PARTY_NOTICES.md). Red and blue arms of matched lightness around a near-white middle;
    red against blue stays apart under every color-vision deficiency (ADR 0001).

    On dark: no published diverging ramp has a dark middle, so this one is derived from RdBu's red
    and blue by ``scripts/derive_dark_diverging.py``: a neutral middle at L* 20 and arms that
    brighten in equal steps to L* 75 (ADR 0001).
    """
    if dark:
        return Palette(
            name="rdbu-dark",
            kind="diverging",
            colors=(
                "#ff958d",
                "#ee756f",
                "#bc645f",
                "#8b534f",
                "#5d423f",
                "#303030",
                "#434957",
                "#556480",
                "#6680ac",
                "#779eda",
                "#88bcff",
            ),  # fmt: skip
            background="dark",
            source=f"Derived from {_RDBU_SOURCE} by scripts/derive_dark_diverging.py",
        )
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
        source=_RDBU_SOURCE,
    )


_BANDS: dict[Background, tuple[str, ...]] = {
    "light": ("#eeeeee", "#d7d7d7", "#c1c1c1", "#ababab", "#969696"),  # L* 94, 86, 78, 70, 62
    "dark": ("#2c2c2c", "#3e3e3e", "#505050", "#636363", "#777777"),  # L* 18, 26, 34, 42, 50
}  # fmt: skip
_BANDS_SOURCE = (
    'gestalt, after Few (2006), "Bullet Graph Design Specification": grays for qualitative ranges'
)


def bands(dark: bool = False) -> Palette:
    """The grays behind a bullet graph's measure, running outward from the background.

    Few (2006), "Bullet Graph Design Specification": qualitative ranges in shades of one gray,
    darker for worse, so they stay behind the measure and survive color blindness and grayscale
    print. Five stops in equal CIELAB L* steps of 8, starting 6 to 7 L* from the background. The
    stop farthest from it stops where the theme's ink still reaches 3:1, so the measure and the
    target stay readable where they cross the worst range.
    """
    background: Background = "dark" if dark else "light"
    return Palette(
        name=f"bands-{background}",
        kind="sequential",
        colors=_BANDS[background],
        background=background,
        source=_BANDS_SOURCE,
    )


def band_colors(ranges: int, dark: bool = False) -> list[str]:
    """The band colors for a bullet with ``ranges`` ranges, from the worst range to the best.

    The worst range takes the stop farthest from the background; the others take the stops
    nearest it, so with fewer than five ranges the bands stay quiet behind the measure (Few
    (2006), "Bullet Graph Design Specification": the worst range is the most intense gray).
    """
    stops = bands(dark).colors
    if not 1 <= ranges <= len(stops):
        raise GestaltError(f"There are {len(stops)} bands; got {ranges} ranges.")
    return [stops[-1], *reversed(stops[: ranges - 1])]
