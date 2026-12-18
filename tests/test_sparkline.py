import re

import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt.palettes import CONTEXT_GRAY, highlight
from gestalt.theme import INK

# Lowest in the middle, highest second to last, and the last value in between.
PRICES = pd.DataFrame({"day": range(6), "price": [3.0, 2.0, 1.0, 4.0, 6.0, 5.0]})
REGIONS = pd.DataFrame(
    [
        {"region": r, "day": d, "sales": scale * v}
        for r, scale in [("North", 1), ("South", 100), ("West", 10_000)]
        for d, v in enumerate([1, 3, 2, 5])
    ]
)


def _svg(chart: object) -> str:
    svg: str = vlc.vegalite_to_svg(chart.to_dict())  # type: ignore[attr-defined]
    return svg


def _points(svg: str) -> list[str]:
    return re.findall(r'aria-roledescription="point"[^>]*?fill="(#[0-9a-fA-F]{6})"', svg)


def test_a_sparkline_is_a_thin_gray_line_with_no_axes() -> None:
    gestalt.use_theme()

    svg = _svg(gestalt.sparkline(PRICES, x="day", y="price"))

    assert "role-axis" not in svg
    (line,) = re.findall(r'aria-roledescription="line mark".*?/>', svg)
    assert f'stroke="{CONTEXT_GRAY}"' in line and 'stroke-width="1"' in line


def test_a_sparkline_is_word_sized() -> None:
    gestalt.use_theme()

    spec = gestalt.sparkline(PRICES, x="day", y="price").to_dict()

    assert (spec["width"], spec["height"]) == (100, 20)


def test_the_last_point_is_in_the_highlight_and_min_and_max_in_ink() -> None:
    gestalt.use_theme()

    svg = _svg(gestalt.sparkline(PRICES, x="day", y="price", marks=("last", "min", "max")))

    assert sorted(_points(svg)) == sorted([highlight(), INK["light"], INK["light"]])


def test_only_the_last_point_by_default() -> None:
    gestalt.use_theme(dark=True)

    svg = _svg(gestalt.sparkline(PRICES, x="day", y="price"))

    assert _points(svg) == [highlight(dark=True)]


def test_the_label_writes_the_last_value() -> None:
    gestalt.use_theme()

    svg = _svg(gestalt.sparkline(PRICES, x="day", y="price", label=True))

    assert re.findall(r'<text[^>]*aria-roledescription="text mark"[^>]*>([^<]+)</text>', svg) == [
        "5"
    ]


def test_an_unknown_mark_is_refused() -> None:
    with pytest.raises(ValueError, match="median"):
        gestalt.sparkline(PRICES, x="day", y="price", marks=("last", "median"))  # type: ignore[arg-type]


def test_by_draws_one_row_per_value_each_on_its_own_y_scale() -> None:
    gestalt.use_theme()

    svg = _svg(gestalt.sparkline(REGIONS, x="day", y="sales", by="region"))

    paths = re.findall(r'aria-roledescription="line mark"[^>]*?d="([^"]+)"', svg)
    heights = [_height(d) for d in paths]
    assert len(paths) == 3
    assert max(heights) - min(heights) < 0.5  # 1, 100 and 10 000 times the same shape


def _height(path: str) -> float:
    ys = [float(y) for y in re.findall(r"[ML]?-?[\d.]+,(-?[\d.]+)", path)]
    return max(ys) - min(ys)


def test_rows_keep_the_order_of_the_data() -> None:
    gestalt.use_theme()
    reordered = pd.concat([REGIONS[REGIONS.region == r] for r in ["West", "North", "South"]])

    svg = _svg(gestalt.sparkline(reordered, x="day", y="sales", by="region"))

    assert re.findall(r"aria-label=\"Title text '(\w+)'\"", svg) == ["West", "North", "South"]


def test_the_last_point_follows_the_x_order_for_named_x_values() -> None:
    gestalt.use_theme()
    months = pd.DataFrame({"month": ["c-Mar", "a-Jan", "b-Feb"], "v": [3.0, 1.0, 2.0]})

    svg = _svg(gestalt.sparkline(months, x="month:O", y="v", label=True))

    assert _points(svg) == [highlight()]
    assert re.findall(r'<text[^>]*aria-roledescription="text mark"[^>]*>([^<]+)</text>', svg) == [
        "3"
    ]


def test_tied_extremes_get_one_point_each() -> None:
    gestalt.use_theme()
    flat = pd.DataFrame({"day": range(4), "v": [1.0, 1.0, 2.0, 2.0]})

    svg = _svg(gestalt.sparkline(flat, x="day", y="v", marks=("min", "max")))

    assert len(_points(svg)) == 2


def test_rows_share_the_x_scale() -> None:
    gestalt.use_theme()

    spec = gestalt.sparkline(REGIONS, x="day", y="sales", by="region").to_dict()

    assert spec["resolve"]["scale"] == {"y": "independent"}
