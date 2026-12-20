import re
from collections.abc import Iterator
from typing import Any

import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt.palettes import CONTEXT_GRAY, categorical, highlight

WIDTHS = [390, 1280]

CITIES = pd.DataFrame({"city": ["Oslo", "Lima", "Pune"], "rating": [3.0, 7.0, 5.0]})


@pytest.fixture(params=[False, True], ids=["light", "dark"])
def dark(request: pytest.FixtureRequest) -> Iterator[bool]:
    gestalt.use_theme(dark=request.param)
    yield request.param
    gestalt.use_theme()


def dot_layer(chart: Any) -> dict[str, Any]:
    """The layer that draws the dots, of a chart or of one panel's spec."""
    spec = chart if isinstance(chart, dict) else chart.to_dict()
    layers = spec.get("layer", [spec])
    found: dict[str, Any] = next(layer for layer in layers if layer["mark"]["type"] == "circle")
    return found


def dot_fills(chart: Any) -> list[str]:
    """Each dot's fill, as drawn, in the order of the data."""
    svg = vlc.vegalite_to_svg(chart.to_dict())
    return re.findall(r'aria-roledescription="circle"[^>]*?fill="(#[0-9a-fA-F]{6})"', svg)


def test_names_on_y_draw_one_dot_each_largest_first_on_an_axis_spanning_the_data(
    dark: bool,
) -> None:
    chart = gestalt.dots(CITIES, x="rating", y="city")

    dots = dot_layer(chart)["encoding"]
    assert dots["y"]["sort"] == ["Lima", "Pune", "Oslo"]
    assert dots["x"]["scale"]["zero"] is False
    assert dot_fills(chart) == [highlight(dark)] * 3
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_highlight_without_a_series_names_rows() -> None:
    gestalt.use_theme()

    chart = gestalt.dots(CITIES, x="rating", y="city", highlight="Pune")

    assert dot_fills(chart) == [CONTEXT_GRAY, CONTEXT_GRAY, highlight(False)]


@pytest.mark.parametrize(
    ("data", "fields", "message"),
    [
        (
            pd.DataFrame({"month": pd.date_range("2027-01-01", periods=2), "v": [1.0, 2.0]}),
            {"x": "v", "y": "month"},
            r"dots\(\) compares named things: 'month' holds dates; use lines\(\)",
        ),
        (CITIES, {"x": "city", "y": "rating"}, "names down the y axis: 'city' holds names; swap"),
        (pd.concat([CITIES, CITIES]), {"x": "rating", "y": "city"}, "aggregate first"),
        (
            pd.DataFrame({"year": [2026, 2027], "rating": [1.0, 2.0]}),
            {"x": "rating", "y": "year"},
            "both hold numbers; convert 'year' to text",
        ),
    ],
    ids=["dates", "names on x", "repeated names", "numbers on both"],
)
def test_dots_refuse_data_they_cannot_draw(
    data: pd.DataFrame, fields: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        gestalt.dots(data, **fields)


# Two years per city; Lima's row comes first (median 7), where 2026 sits left of 2025.
YEARS = pd.DataFrame(
    {
        "city": ["Oslo", "Lima", "Pune"] * 2,
        "year": ["2025"] * 3 + ["2026"] * 3,
        "rating": [3.0, 8.0, 5.0, 4.0, 6.0, 5.5],
    }
)


def test_each_series_takes_a_dot_per_row_and_a_color_named_in_the_first_rows_order(
    dark: bool,
) -> None:
    chart = gestalt.dots(YEARS, x="rating", y="city", series="year")

    dots = dot_layer(chart)["encoding"]
    assert dots["y"]["sort"] == ["Lima", "Pune", "Oslo"]  # by median: 7, 5.25, 3.5
    colors = categorical(dark).colors
    assert dots["color"]["scale"] == {"domain": ["2026", "2025"], "range": [colors[0], colors[1]]}
    assert dots["color"]["legend"]["values"] == ["2026", "2025"]
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_highlight_with_a_series_names_series() -> None:
    gestalt.use_theme()

    chart = gestalt.dots(YEARS, x="rating", y="city", series="year", highlight="2025")

    color = dot_layer(chart)["encoding"]["color"]
    assert color["scale"]["range"] == [CONTEXT_GRAY, highlight(False)]  # 2026, 2025
    assert color["legend"]["values"] == ["2025"]


def many_years(count: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "city": ["Oslo", "Lima"] * count,
            "year": [str(2020 + i) for i in range(count) for _ in range(2)],
            "rating": [float(i) for i in range(2 * count)],
        }
    )


def test_more_series_than_colors_fall_back_to_small_multiples(dark: bool) -> None:
    advice = (
        "palette. gestalt drew small multiples instead; pass small_multiples=True to ask for "
        "this, or draw fewer series."
    )
    with pytest.warns(gestalt.FallbackWarning, match=re.escape(advice) + "$"):
        chart = gestalt.dots(many_years(8), x="rating", y="city", series="year")

    assert len(chart.to_dict()["vconcat"]) == 8
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_focus_of_more_series_than_colors_is_refused() -> None:
    gestalt.use_theme()
    years = [str(2020 + i) for i in range(6)]

    with pytest.raises(ValueError, match="highlight fewer"):
        gestalt.dots(many_years(8), x="rating", y="city", series="year", highlight=years)


def test_small_multiples_of_dots_stack_one_titled_panel_per_series(dark: bool) -> None:
    chart = gestalt.dots(YEARS, x="rating", y="city", series="year", small_multiples=True)

    panels = chart.to_dict()["vconcat"]
    assert [p["title"]["text"] for p in panels] == ["2025", "2026"]
    assert {tuple(dot_layer(p)["encoding"]["y"]["sort"]) for p in panels} == {
        ("Lima", "Pune", "Oslo")
    }
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_an_ordered_category_on_y_keeps_its_own_order() -> None:
    gestalt.use_theme()
    scale = ["disagree", "neutral", "agree"]
    answers = pd.Categorical(["agree", "neutral", "disagree"], scale, ordered=True)
    survey = pd.DataFrame({"answer": answers, "share": [0.5, 0.2, 0.3]})

    chart = gestalt.dots(survey, x="share", y="answer")

    assert dot_layer(chart)["encoding"]["y"]["sort"] == ["disagree", "neutral", "agree"]
