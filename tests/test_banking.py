"""Arc-length banking (Talbot, Gerth & Hanrahan 2011), tested against what the paper states."""

import math

import pytest

from gestalt.layout import banked_ratio


def test_a_straight_line_banks_to_45_degrees() -> None:
    assert banked_ratio([[(0, 0), (10, 3)]]) == pytest.approx(1.0)


def ellipse(a: float, b: float) -> list[tuple[float, float]]:
    steps = 360
    return [
        (a * math.cos(2 * math.pi * i / steps), b * math.sin(2 * math.pi * i / steps))
        for i in range(steps + 1)
    ]


def test_an_ellipse_banks_to_a_circle() -> None:
    assert banked_ratio([ellipse(40, 3)]) == pytest.approx(1.0, rel=1e-3)


def test_lines_whose_segments_share_one_steepness_bank_to_45_degrees() -> None:
    zigzag = [(i, i % 2) for i in range(9)]

    assert banked_ratio([zigzag]) == pytest.approx(8.0)


def test_the_ratio_does_not_change_when_the_data_are_rescaled() -> None:
    walk = [(0, 0), (1, 3), (2, 2), (3, 7), (5, 6)]
    rescaled = [(1000 + 30 * x, -0.01 * y) for x, y in walk]

    assert banked_ratio([rescaled]) == pytest.approx(banked_ratio([walk]))


@pytest.mark.parametrize(
    "lines",
    [[], [[(0, 1)], [(2, 3)]], [[(0, 1), (2, 1)]], [[(4, 0), (4, 5)]]],
    ids=["no lines", "single points", "flat", "one x"],
)
def test_lines_without_slopes_have_no_banking(lines: list[list[tuple[float, float]]]) -> None:
    assert banked_ratio(lines) is None
