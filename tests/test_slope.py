import re
from collections.abc import Iterator
from typing import Any

import pandas as pd
import pytest

import gestalt
from gestalt import layout
from gestalt.palettes import CONTEXT_GRAY, highlight

WIDTHS = [390, 1280]

SALES = pd.DataFrame(
    {
        "year": [2020, 2025] * 3,
        "region": ["East", "East", "West", "West", "North", "North"],
        "sales": [112, 131, 140, 98, 60, 75],
    }
)


@pytest.fixture(params=[False, True], ids=["light", "dark"])
def dark(request: pytest.FixtureRequest) -> Iterator[bool]:
    gestalt.use_theme(dark=request.param)
    yield request.param
    gestalt.use_theme()


def names(chart: Any) -> list[str]:
    """The text of every label the chart draws for its data, as drawn at 600px."""
    root = layout.scene(layout.at_width(chart.to_dict(), 600))
    return sorted(label.text for label in layout.labels(root))


def line_layers(chart: Any) -> list[dict[str, Any]]:
    """The layers that draw lines, bottom to top."""
    spec = chart.to_dict()
    return [layer for layer in spec["layer"] if layer["mark"]["type"] == "line"]


def test_each_series_is_named_with_its_value_at_both_ends_in_ink_with_no_value_axis(
    dark: bool,
) -> None:
    chart = gestalt.slope(SALES, x="year", y="sales", series="region")

    assert names(chart) == [
        "131 East",
        "75 North",
        "98 West",
        "East 112",
        "North 60",
        "West 140",
    ]
    (drawn,) = line_layers(chart)
    assert drawn["mark"]["color"] == gestalt.theme.INK["dark" if dark else "light"]
    assert drawn["encoding"]["y"]["axis"] is None
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_numbers_take_thousands_separators_and_only_the_decimals_the_data_uses() -> None:
    gestalt.use_theme()
    prices = pd.DataFrame(
        {
            "year": ["2020", "2025"] * 2,
            "item": ["Rent", "Rent", "Bread", "Bread"],
            "price": [1250.0, 1400.0, 3.5, 12.75],
        }
    )

    chart = gestalt.slope(prices, x="year", y="price", series="item")

    assert names(chart) == ["1,400 Rent", "12.75 Bread", "Bread 3.5", "Rent 1,250"]


def test_an_ordered_categorical_keeps_its_own_order_and_counts_only_the_points_it_holds() -> None:
    gestalt.use_theme()
    order = pd.CategoricalDtype(["after", "unused", "before"], ordered=True)
    terms = SALES.assign(year=SALES["year"].map({2020: "before", 2025: "after"}).astype(order))

    chart = gestalt.slope(terms, x="year", y="sales", series="region")

    assert chart.to_dict()["layer"][0]["encoding"]["x"]["sort"] == ["after", "before"]


def test_names_that_would_collide_move_apart_and_pass() -> None:
    gestalt.use_theme()
    close = pd.DataFrame(
        {
            "year": [2020, 2025] * 3,
            "region": ["East", "East", "North", "North", "West", "West"],
            # 3 units apart on a 40-123 scale is 11px: less than a name's height.
            "sales": [100.0, 120.0, 103.0, 123.0, 40.0, 60.0],
        }
    )

    chart = gestalt.slope(close, x="year", y="sales", series="region")

    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_highlight_puts_series_in_focus_over_the_rest_in_context_gray() -> None:
    gestalt.use_theme()

    chart = gestalt.slope(SALES, x="year", y="sales", series="region", highlight="East")

    context, focus = line_layers(chart)
    assert context["encoding"]["color"] == {"value": CONTEXT_GRAY}
    assert focus["encoding"]["color"]["scale"]["range"] == [highlight(False)]
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_names_crowded_at_an_end_are_tied_to_their_points_by_leaders_and_pass() -> None:
    gestalt.use_theme()
    # Eight regions, three tied at 50 and the rest close by on the right: the names must move.
    start = [10, 20, 30, 40, 60, 70, 80, 90]
    end = [50, 50, 50, 52, 47, 55, 45, 58]
    crowded = pd.DataFrame(
        {"year": year, "region": f"R{i}", "sales": value}
        for i, pair in enumerate(zip(start, end, strict=True))
        for year, value in zip([2020, 2025], pair, strict=True)
    )

    chart = gestalt.slope(crowded, x="year", y="sales", series="region")

    (leaders,) = [layer for layer in chart.to_dict()["layer"] if layer["mark"]["type"] == "rule"]
    assert leaders["encoding"]["y2"] == {"field": "sales"}
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_names_with_room_take_no_leaders() -> None:
    gestalt.use_theme()

    chart = gestalt.slope(SALES, x="year", y="sales", series="region")

    assert [layer for layer in chart.to_dict()["layer"] if layer["mark"]["type"] == "rule"] == []


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (
            pd.DataFrame({"year": [2020, 2022, 2025], "region": ["E"] * 3, "sales": [1, 2, 3]}),
            "slope() compares two points: 'year' holds 3; use lines().",
        ),
        (
            pd.DataFrame(
                {"year": [2020, 2025, 2020], "region": ["E", "E", "W"], "sales": [1, 2, 3]}
            ),
            "slope() draws each series at both points: W has no value at 2025; drop it from the "
            "data.",
        ),
        (
            SALES.assign(sales=SALES["sales"].astype(str)),
            "slope() draws 'sales' as a quantity: its column holds str; convert it to numbers.",
        ),
    ],
    ids=["three-points", "missing-point", "non-numeric"],
)
def test_data_slope_cannot_draw_is_refused_with_the_rule_it_breaks(
    data: pd.DataFrame, message: str
) -> None:
    gestalt.use_theme()

    with pytest.raises(ValueError, match=re.escape(message)):
        gestalt.slope(data, x="year", y="sales", series="region")


def test_a_focus_of_more_series_than_colors_is_refused() -> None:
    gestalt.use_theme()
    many = pd.DataFrame(
        {
            "year": [2020, 2025] * 8,
            "region": [f"R{i}" for i in range(8) for _ in range(2)],
            "sales": [float(10 * i + j) for i in range(8) for j in range(2)],
        }
    )

    message = (
        "slope() tells series apart by color: 6 series is more than the 5 colors of the light "
        "palette; highlight fewer."
    )
    with pytest.raises(ValueError, match=re.escape(message)):
        gestalt.slope(
            many, x="year", y="sales", series="region", highlight=[f"R{i}" for i in range(6)]
        )
