import pytest

from gestalt import check
from gestalt.palettes import CONTEXT_GRAY, Palette, categorical, diverging, highlight, sequential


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

    with pytest.raises(ValueError, match="odd number"):
        Palette("no middle", "diverging", even, "light", "test")


def test_the_dark_palettes_pass_every_check() -> None:
    dark_palettes = (categorical(dark=True), sequential(dark=True), diverging(dark=True))
    gray = Palette("context gray", "categorical", (CONTEXT_GRAY,), "dark", "gestalt")

    assert [check(p) for p in (*dark_palettes, gray)] == [[], [], [], []]


def test_the_dark_highlight_is_orange() -> None:
    assert highlight(dark=True) == categorical(dark=True).colors[0] == "#E69F00"
