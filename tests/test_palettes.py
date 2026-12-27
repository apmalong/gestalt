import pytest
from coloraide import Color

from gestalt import GestaltError, check
from gestalt.palettes import (
    CONTEXT_GRAY,
    Background,
    Palette,
    bands,
    categorical,
    diverging,
    highlight,
    sequential,
)
from gestalt.theme import INK


def test_the_shipped_palettes_pass_every_check() -> None:
    assert [check(p) for p in (categorical(), sequential(), diverging())] == [[], [], []]


def test_context_gray_and_the_highlight_pass_contrast_on_light() -> None:
    singles = [
        Palette(name, "categorical", (color,), "light", "gestalt")
        for name, color in [("context gray", CONTEXT_GRAY), ("highlight", highlight())]
    ]

    assert [check(p) for p in singles] == [[], []]


def test_the_highlight_is_the_first_categorical_color() -> None:
    assert highlight() == categorical().colors[0]


def test_a_palette_hands_altair_a_scale_whose_range_is_its_colors() -> None:
    scale = categorical().scale()

    assert scale.to_dict() == {"range": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#000000"]}


def test_a_ramp_blends_between_its_stops_in_lab() -> None:
    assert sequential().scale().to_dict()["interpolate"] == "lab"


def test_a_diverging_palette_needs_a_middle_stop() -> None:
    even = diverging().colors[:5] + diverging().colors[6:]

    with pytest.raises(GestaltError, match="odd number"):
        Palette("no middle", "diverging", even, "light", "test")


def test_the_dark_palettes_pass_every_check() -> None:
    dark_palettes = (categorical(dark=True), sequential(dark=True), diverging(dark=True))
    gray = Palette("context gray", "categorical", (CONTEXT_GRAY,), "dark", "gestalt")

    assert [check(p) for p in (*dark_palettes, gray)] == [[], [], [], []]


def test_the_dark_highlight_is_orange() -> None:
    assert highlight(dark=True) == categorical(dark=True).colors[0] == "#E69F00"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_the_bands_pass_every_check(dark: bool) -> None:
    assert check(bands(dark)) == []


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_the_ink_stays_readable_on_the_band_farthest_from_the_background(dark: bool) -> None:
    background: Background = "dark" if dark else "light"

    ratio = Color(INK[background]).contrast(Color(bands(dark).colors[-1]), method="wcag21")

    assert ratio >= 3.0


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_the_bands_are_five_grays(dark: bool) -> None:
    colors = bands(dark).colors

    assert len(colors) == 5
    assert all(c[1:3] == c[3:5] == c[5:7] for c in colors)  # red, green and blue equal
