import re

import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt.palettes import bands
from gestalt.theme import INK

SCORES = pd.DataFrame(
    [
        {"kpi": "Revenue", "actual": 270, "goal": 250, "poor": 150, "fair": 225, "good": 300},
        {"kpi": "Profit", "actual": 22, "goal": 27, "poor": 20, "fair": 25, "good": 30},
    ]
)


def _bullet(ranges: list[str]) -> str:
    chart = gestalt.bullet(SCORES, label="kpi", value="actual", target="goal", ranges=ranges)
    svg: str = vlc.vegalite_to_svg(chart.to_dict())
    return svg


def _fills(svg: str, role: str) -> list[str]:
    return re.findall(rf'aria-roledescription="{role}"[^>]*?fill="(#[0-9a-fA-F]{{6}})"', svg)


def test_a_bullet_fills_its_bands_worst_range_darkest_and_draws_the_measure_in_ink() -> None:
    gestalt.use_theme()
    stops = bands().colors

    svg = _bullet(["poor", "fair", "good"])

    fills = _fills(svg, "bar")
    band_fills = [f for f in fills if f in stops]
    assert set(band_fills) == {stops[0], stops[1], stops[-1]}
    assert fills.count(INK["light"]) == len(SCORES)  # one measure bar per row


def test_the_worst_range_takes_the_darkest_band() -> None:
    gestalt.use_theme()

    chart = gestalt.bullet(
        SCORES, label="kpi", value="actual", target="goal", ranges=["poor", "fair", "good"]
    )

    scales = [
        layer["encoding"]["color"]["scale"]
        for layer in chart.to_dict()["spec"]["layer"]
        if "scale" in layer["encoding"].get("color", {})
    ]
    assert scales == [
        {
            "domain": ["poor", "fair", "good"],
            "range": [bands().colors[-1], bands().colors[1], bands().colors[0]],
        }
    ]


def test_the_target_is_a_tick_in_ink() -> None:
    gestalt.use_theme()

    svg = _bullet(["poor", "fair", "good"])

    ticks = re.findall(r'aria-roledescription="tick"[^>]*?fill="(#[0-9a-fA-F]{6})"', svg)
    assert ticks == [INK["light"]] * len(SCORES)


def test_on_dark_the_measure_is_drawn_in_the_dark_ink() -> None:
    gestalt.use_theme(dark=True)

    svg = _bullet(["poor", "good"])

    assert _fills(svg, "bar").count(INK["dark"]) == len(SCORES)


@pytest.mark.parametrize("ranges", [["poor"], ["a", "b", "c", "d", "e", "f"]], ids=["one", "six"])
def test_a_bullet_takes_two_to_five_ranges(ranges: list[str]) -> None:
    with pytest.raises(ValueError, match="2 to 5"):
        gestalt.bullet(SCORES, label="kpi", value="actual", target="goal", ranges=ranges)


def test_the_bullets_keep_the_order_of_the_data() -> None:
    gestalt.use_theme()

    svg = _bullet(["poor", "good"])

    labels = re.findall(r"role-axis-label.*?<text[^>]*>(\w+)</text>", svg)
    labels = [label for label in labels if not label.isdigit()]
    assert labels == list(SCORES["kpi"])
