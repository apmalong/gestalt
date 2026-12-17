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
