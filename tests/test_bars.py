import re
from collections.abc import Iterator
from typing import Any

import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt.palettes import CONTEXT_GRAY, highlight

WIDTHS = [390, 1280]

SALES = pd.DataFrame({"region": ["West", "East", "North"], "sales": [20.0, 50.0, 35.0]})


@pytest.fixture(params=[False, True], ids=["light", "dark"])
def dark(request: pytest.FixtureRequest) -> Iterator[bool]:
    gestalt.use_theme(dark=request.param)
    yield request.param
    gestalt.use_theme()


def bar_layer(chart: Any) -> dict[str, Any]:
    """The layer that draws the bars, of a chart or of one panel's spec."""
    spec = chart if isinstance(chart, dict) else chart.to_dict()
    layers = spec.get("layer", [spec])
    found: dict[str, Any] = next(layer for layer in layers if layer["mark"]["type"] == "bar")
    return found


def test_names_on_y_draw_horizontal_bars_longest_first_from_zero(dark: bool) -> None:
    chart = gestalt.bars(SALES, x="sales", y="region")

    bars = bar_layer(chart)["encoding"]
    assert bars["y"]["sort"] == ["East", "North", "West"]
    assert bars["x"]["scale"]["zero"] is True
    assert gestalt.check(chart, widths=WIDTHS) == []


MONTHS = pd.DataFrame(
    {"month": pd.to_datetime(["2027-03-01", "2027-01-01", "2027-02-01"]), "sales": [3.0, 1.0, 2.0]}
)


def test_dates_on_x_draw_vertical_bars_in_date_order(dark: bool) -> None:
    chart = gestalt.bars(MONTHS, x="month", y="sales")

    bars = bar_layer(chart)["encoding"]
    assert bars["x"]["field"] == "month"
    assert bars["x"]["type"] == "ordinal"
    assert bars["x"].get("sort") in (None, "ascending")
    assert bars["y"]["scale"]["zero"] is True
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_an_ordered_category_on_x_keeps_its_own_order() -> None:
    gestalt.use_theme()
    answers = pd.Categorical(
        ["agree", "disagree", "neutral"], ["disagree", "neutral", "agree"], True
    )
    survey = pd.DataFrame({"answer": answers, "count": [12, 5, 7]})

    bars = bar_layer(gestalt.bars(survey, x="answer", y="count"))["encoding"]

    assert bars["x"]["sort"] == ["disagree", "neutral", "agree"]


def test_negative_values_grow_from_a_zero_rule_in_ink() -> None:
    gestalt.use_theme()
    chart = gestalt.bars(SALES.assign(sales=[20.0, -5.0, 35.0]), x="sales", y="region")

    rule = next(layer for layer in chart.to_dict()["layer"] if layer["mark"]["type"] == "rule")
    assert rule["mark"]["color"] == gestalt.theme.INK["light"]
    assert rule["encoding"]["x"]["datum"] == 0


@pytest.mark.parametrize(
    ("data", "fields", "message"),
    [
        (SALES, {"x": "region", "y": "sales"}, "names down the y axis: 'region' holds names; swap"),
        (MONTHS, {"x": "sales", "y": "month"}, "time along the x axis: 'month' holds dates; swap"),
        (pd.concat([SALES, SALES]), {"x": "sales", "y": "region"}, "aggregate first"),
        (
            SALES.assign(r=["a", "b", "a"]),
            {"x": "sales", "y": "region", "series": "r"},
            "pass small_multiples=True",
        ),
        (
            pd.DataFrame({"year": [2026, 2027], "sales": [1.0, 2.0]}),
            {"x": "year", "y": "sales"},
            "both hold numbers; convert one to text or dates",
        ),
    ],
    ids=["names on x", "dates on y", "repeated names", "series alone", "numbers on both"],
)
def test_bars_refuse_data_they_cannot_draw(
    data: pd.DataFrame, fields: dict[str, Any], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        gestalt.bars(data, **fields)


def bar_fills(chart: Any) -> list[str]:
    """Each bar's fill, as drawn."""
    svg = vlc.vegalite_to_svg(chart.to_dict())
    return re.findall(r'aria-roledescription="bar"[^>]*?fill="(#[0-9a-fA-F]{6})"', svg)


def test_every_bar_takes_one_color(dark: bool) -> None:
    fills = bar_fills(gestalt.bars(SALES, x="sales", y="region"))

    assert fills == [highlight(dark)] * len(SALES)


def test_highlighted_bars_take_the_highlight_and_the_rest_context_gray(dark: bool) -> None:
    chart = gestalt.bars(SALES, x="sales", y="region", highlight="North")

    # The drawing lists the bars in the order of the data: West, East, North.
    assert bar_fills(chart) == [CONTEXT_GRAY, CONTEXT_GRAY, highlight(dark)]
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_highlight_that_names_no_bar_is_refused() -> None:
    with pytest.raises(ValueError, match="'Atlantis' is not one of them; pick from"):
        gestalt.bars(SALES, x="sales", y="region", highlight="Atlantis")


YEARS = pd.DataFrame(
    {
        "region": ["East", "West", "North"] * 3,
        "year": ["2025"] * 3 + ["2026"] * 3 + ["2027"] * 3,
        "sales": [5.0, 3.0, 4.0, 6.0, 2.0, 4.0, 7.0, 3.0, 5.0],
    }
)


def panels(chart: Any) -> list[dict[str, Any]]:
    """The panels of a small-multiples chart, top to bottom."""
    found: list[dict[str, Any]] = chart.to_dict()["vconcat"]
    return found


def test_small_multiples_of_bars_name_each_panel_at_its_left(dark: bool) -> None:
    chart = gestalt.bars(YEARS, x="sales", y="region", series="year", small_multiples=True)

    stacked = panels(chart)
    names = [bar_layer(p)["encoding"]["y"] for p in stacked]
    assert [n["axis"]["title"] for n in names] == ["2025", "2026", "2027"]
    assert all("title" not in p for p in stacked)  # no title above a panel
    assert {tuple(n["sort"]) for n in names} == {("East", "North", "West")}  # by median
    assert chart.to_dict()["resolve"]["scale"] == {"x": "shared", "y": "shared"}
    shown = [bar_layer(p)["encoding"]["x"]["axis"]["labels"] for p in stacked]
    assert shown == [False, False, True]  # numbers under the last panel only
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_small_multiples_of_bars_over_time_are_compact_rows_like_sparklines(dark: bool) -> None:
    twice = pd.concat([MONTHS.assign(shop="A"), MONTHS.assign(shop="B")])

    chart = gestalt.bars(twice, x="month", y="sales", series="shop", small_multiples=True)

    stacked = panels(chart)
    assert [p["height"] for p in stacked] == [24, 24]
    assert [bar_layer(p)["encoding"]["y"]["axis"]["title"] for p in stacked] == ["A", "B"]
    assert [bar_layer(p)["encoding"]["x"]["axis"] is None for p in stacked] == [True, False]
    numbers = [p["layer"][1]["encoding"]["y"]["axis"]["labelOpacity"] for p in stacked]
    assert numbers == [1, 0]  # the numbers show at the right of the first row only
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_small_multiples_of_bars_are_context_gray_without_a_highlight(dark: bool) -> None:
    chart = gestalt.bars(YEARS, x="sales", y="region", series="year", small_multiples=True)

    assert bar_fills(chart) == [CONTEXT_GRAY] * 9


def test_a_highlight_in_small_multiples_names_a_series() -> None:
    gestalt.use_theme()
    chart = gestalt.bars(
        YEARS, x="sales", y="region", series="year", highlight="2027", small_multiples=True
    )

    assert bar_fills(chart) == [CONTEXT_GRAY] * 6 + [highlight(False)] * 3


def test_a_highlight_on_bars_over_time_names_a_date() -> None:
    gestalt.use_theme()

    chart = gestalt.bars(MONTHS, x="month", y="sales", highlight=pd.Timestamp("2027-01-01"))

    # The drawing lists the bars in the order of the data: March, January, February.
    assert bar_fills(chart) == [CONTEXT_GRAY, highlight(False), CONTEXT_GRAY]
