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
    chart = gestalt.bullet(SCORES, y="kpi", x="actual", target="goal", ranges=ranges)
    svg: str = vlc.vegalite_to_svg(chart.to_dict())
    return svg


def _color_scales(spec: object) -> list[object]:
    """Every color scale in a Vega-Lite spec, wherever the chart's structure puts it."""
    if isinstance(spec, list):
        return [scale for item in spec for scale in _color_scales(item)]
    if not isinstance(spec, dict):
        return []
    color = spec.get("encoding", {}).get("color", {})
    found = [color["scale"]] if "scale" in color else []
    return found + [s for value in spec.values() for s in _color_scales(value)]


def _fills(svg: str, role: str) -> list[str]:
    return re.findall(rf'aria-roledescription="{role}"[^>]*?fill="(#[0-9a-fA-F]{{6}})"', svg)


def test_a_bullet_draws_its_worst_range_farthest_from_the_background_and_the_measure_in_ink() -> (
    None
):
    gestalt.use_theme()
    stops = bands().colors

    svg = _bullet(["poor", "fair", "good"])

    # Every band starts at zero, so a row's bands from narrowest to widest run worst to best.
    bands_by_width = sorted(
        (float(width), fill)
        for width, fill in re.findall(
            r'aria-roledescription="bar"[^>]*?d="M0,0h([\d.]+)v[\d.]+h-[\d.]+Z"[^>]*?fill="(#[0-9a-fA-F]{6})"',
            svg.split("Profit")[0],
        )
        if fill in stops
    )
    assert [fill for _, fill in bands_by_width] == [stops[-1], stops[1], stops[0]]
    assert _fills(svg, "bar").count(INK["light"]) == len(SCORES)  # one measure bar per row


def test_the_worst_range_takes_the_band_farthest_from_the_background() -> None:
    gestalt.use_theme()

    chart = gestalt.bullet(
        SCORES, y="kpi", x="actual", target="goal", ranges=["poor", "fair", "good"]
    )

    stops = bands().colors
    expected = {"domain": ["poor", "fair", "good"], "range": [stops[-1], stops[1], stops[0]]}
    scales = _color_scales(chart.to_dict())
    assert scales
    assert all(scale == expected for scale in scales)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_the_target_is_a_tick_in_ink(dark: bool) -> None:
    gestalt.use_theme(dark=dark)

    svg = _bullet(["poor", "fair", "good"])

    assert _fills(svg, "tick") == [INK["dark" if dark else "light"]] * len(SCORES)


def test_on_dark_the_measure_is_drawn_in_the_dark_ink() -> None:
    gestalt.use_theme(dark=True)

    svg = _bullet(["poor", "good"])

    assert _fills(svg, "bar").count(INK["dark"]) == len(SCORES)


@pytest.mark.parametrize("ranges", [["poor"], ["a", "b", "c", "d", "e", "f"]], ids=["one", "six"])
def test_a_bullet_takes_two_to_five_ranges(ranges: list[str]) -> None:
    with pytest.raises(gestalt.GestaltError, match="2 to 5"):
        gestalt.bullet(SCORES, y="kpi", x="actual", target="goal", ranges=ranges)


def test_the_bullets_keep_the_order_of_the_data() -> None:
    gestalt.use_theme()

    svg = _bullet(["poor", "good"])

    labels = re.findall(r"role-axis-label.*?<text[^>]*>(\w+)</text>", svg)
    labels = [label for label in labels if not label.isdigit()]
    assert labels == list(SCORES["kpi"])


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_a_bullet_carries_its_theme_and_passes_the_layout_check(dark: bool) -> None:
    gestalt.use_theme(dark=dark)

    chart = gestalt.bullet(SCORES, x="actual", y="kpi", target="goal", ranges=["poor", "good"])

    assert chart.to_dict()["config"] == gestalt.theme_config(dark)["config"]
    assert gestalt.check(chart) == []


def test_the_old_field_names_are_refused() -> None:
    with pytest.raises(TypeError):
        gestalt.bullet(SCORES, label="kpi", value="actual", target="goal", ranges=["a", "b"])  # type: ignore[call-arg]
