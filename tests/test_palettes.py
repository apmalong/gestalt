from gestalt import check
from gestalt.palettes import CONTEXT_GRAY, Palette, categorical, highlight


def test_the_shipped_categorical_palette_passes_every_check() -> None:
    assert check(categorical()) == []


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
