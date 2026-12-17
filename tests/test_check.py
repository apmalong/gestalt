from gestalt import check
from gestalt.palettes import Palette

THREE_TO_ONE = 3.0


def test_a_color_below_three_to_one_against_its_background_is_a_contrast_problem() -> None:
    palette = Palette(
        name="with yellow",
        kind="categorical",
        colors=("#0072B2", "#F0E442"),  # Okabe–Ito blue and yellow
        background="light",
        source="test",
    )

    problems = check(palette)

    assert [(p.rule, p.colors, p.threshold) for p in problems] == [
        ("contrast", ("#F0E442",), THREE_TO_ONE)
    ]
    assert problems[0].measured < THREE_TO_ONE


TABLEAU10 = (
    "#4c78a8", "#f58518", "#e45756", "#72b7b2", "#54a24b",
    "#eeca3b", "#b279a2", "#ff9da6", "#9d755d", "#bab0ac",
)  # fmt: skip


def test_categorical_colors_that_merge_under_color_blindness_are_separation_problems() -> None:
    # Vega's default palette; on dark every color passes contrast, so only separation can fail.
    palette = Palette("tableau10", "categorical", TABLEAU10, "dark", "Vega")

    problems = check(palette)

    assert {p.rule for p in problems} == {"color-blind separation"}
    assert {p.vision for p in problems} == {"protan", "deutan", "tritan"}
    assert all(len(p.colors) == 2 and p.measured < p.threshold == 10 for p in problems)


# Known-bad inputs are built from the published source values, not from gestalt's own palettes, so
# the tests stay independent of the code under test.
VIRIDIS_LIGHT = (
    "#fde725", "#addc30", "#5ec962", "#28ae80", "#21918c",
    "#2c728e", "#3b528b", "#472d7b", "#440154",
)  # fmt: skip


def test_a_sequential_ramp_out_of_lightness_order_is_a_lightness_order_problem() -> None:
    shuffled = VIRIDIS_LIGHT[:3] + VIRIDIS_LIGHT[5:6] + VIRIDIS_LIGHT[3:5] + VIRIDIS_LIGHT[6:]
    palette = Palette("shuffled viridis", "sequential", shuffled, "light", "test")

    assert [p.rule for p in check(palette)] == ["lightness order"]


RDBU = (
    "#67001f", "#b2182b", "#d6604d", "#f4a582", "#fddbc7", "#f7f7f7",
    "#d1e5f0", "#92c5de", "#4393c3", "#2166ac", "#053061",
)  # fmt: skip


def test_diverging_arms_of_unequal_lightness_are_an_arm_balance_problem() -> None:
    # The blue arm's second stop is far lighter than its red mirror, #f4a582.
    lopsided = RDBU[:7] + ("#c6dfee",) + RDBU[8:]
    palette = Palette("lopsided RdBu", "diverging", lopsided, "light", "test")

    problems = check(palette)

    assert [(p.rule, p.colors, p.threshold) for p in problems] == [
        ("arm balance", ("#f4a582", "#c6dfee"), 5.0)
    ]


def test_a_diverging_middle_that_is_not_nearest_the_background_is_a_lightness_order_problem() -> (
    None
):
    swapped = RDBU[:4] + (RDBU[5], RDBU[4]) + RDBU[6:]
    palette = Palette("swapped RdBu", "diverging", swapped, "light", "test")

    assert {p.rule for p in check(palette)} >= {"lightness order"}


def test_okabe_ito_purple_merges_with_orange_under_tritanopia_on_dark() -> None:
    # The seven Okabe–Ito colors that pass contrast on dark (black is too dark).
    seven = ("#E69F00", "#56B4E9", "#009E73", "#F0E442", "#D55E00", "#CC79A7", "#0072B2")
    palette = Palette("okabe-ito with purple", "categorical", seven, "dark", "test")

    problems = check(palette)

    assert [(p.rule, p.colors, p.vision) for p in problems] == [
        ("color-blind separation", ("#E69F00", "#CC79A7"), "tritan")
    ]
