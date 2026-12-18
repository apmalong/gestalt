from collections.abc import Iterator, Mapping

import pandas as pd
import pytest

import gestalt

WIDTHS = [390, 1280]

# Five regions whose lines end 20 units apart on a 0–100 scale.
ENDS = {"East": 10, "North": 30, "South": 50, "West": 70, "Central": 90}


MONTHS = pd.date_range("2027-01-01", periods=6, freq="MS")


def sales(ends: Mapping[str, float] = ENDS) -> pd.DataFrame:
    rows = [
        {"month": month, "region": region, "sales": 50 + (end - 50) * step / 5}
        for region, end in ends.items()
        for step, month in enumerate(MONTHS)
    ]
    return pd.DataFrame(rows)


@pytest.fixture(params=[False, True], ids=["light", "dark"])
def dark(request: pytest.FixtureRequest) -> Iterator[bool]:
    gestalt.use_theme(dark=request.param)
    yield request.param
    gestalt.use_theme()


def test_lines_types_fields_from_their_columns_and_names_each_line_at_its_end() -> None:
    spec = gestalt.lines(sales(), x="month", y="sales", series="region").to_dict()

    drawn, names = spec["layer"]
    assert drawn["encoding"]["x"]["type"] == "temporal"
    assert drawn["encoding"]["y"]["type"] == "quantitative"
    assert drawn["encoding"]["color"]["legend"] is None
    assert names["mark"]["type"] == "text"
    assert names["encoding"]["text"]["field"] == "region"


def test_lines_carry_their_theme(dark: bool) -> None:
    spec = gestalt.lines(sales(), x="month", y="sales", series="region").to_dict()

    assert spec["config"] == gestalt.theme_config(dark)["config"]


def test_lines_pass_the_layout_check(dark: bool) -> None:
    chart = gestalt.lines(sales(), x="month", y="sales", series="region")

    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_single_line_has_no_names_and_passes() -> None:
    one = sales({"East": 10})

    chart = gestalt.lines(one, x="month", y="sales")

    assert "layer" not in chart.to_dict()
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_numeric_axes_span_the_data_rather_than_zero() -> None:
    years = pd.DataFrame({"year": [2025, 2026, 2027], "sales": [90, 95, 99]})

    spec = gestalt.lines(years, x="year", y="sales").to_dict()

    assert spec["encoding"]["x"]["scale"] == {"zero": False}
    assert spec["encoding"]["y"]["scale"] == {"zero": False}


def test_categories_on_x_are_drawn_in_the_order_the_data_gives() -> None:
    rows = [("Q4", "a", 10), ("Q1", "a", 20), ("Q4", "b", 80), ("Q1", "b", 90)]
    quarters = pd.DataFrame(rows, columns=["quarter", "region", "sales"])

    drawn = gestalt.lines(quarters, x="quarter", y="sales", series="region").to_dict()["layer"][0]

    assert drawn["encoding"]["x"]["sort"] == ["Q4", "Q1"]


@pytest.mark.filterwarnings("error::gestalt.FallbackWarning")
def test_names_of_lines_ending_close_together_move_apart(dark: bool) -> None:
    # East and North end 3 units apart: their names would cover each other where they end.
    close = sales({"East": 55, "North": 58, "South": 20, "West": 85})

    chart = gestalt.lines(close, x="month", y="sales", series="region")

    assert gestalt.check(chart, widths=WIDTHS) == []


def test_names_that_cannot_be_told_apart_at_the_line_ends_fall_back_to_a_sorted_legend() -> None:
    # Five lines that start apart and end within half a unit: no name can sit nearer its own line.
    starts = {"Central": 90, "West": 70, "South": 50, "North": 30, "East": 10}
    close = pd.DataFrame(
        [
            {"month": month, "region": region, "sales": value}
            for i, (region, start) in enumerate(starts.items())
            for month, value in zip(MONTHS[:2], (start, 50 + 0.1 * (4 - i)), strict=True)
        ]
    )

    with pytest.warns(gestalt.FallbackWarning, match="drew a legend instead"):
        chart = gestalt.lines(close, x="month", y="sales", series="region")

    color = chart.to_dict()["encoding"]["color"]
    assert color["scale"]["domain"] == ["Central", "West", "South", "North", "East"]
    assert gestalt.check(chart, widths=WIDTHS) == []


@pytest.mark.parametrize(
    ("data", "fields", "message"),
    [
        (pd.concat([sales(), sales()]), {}, "aggregate first"),
        (sales(), {"y": "revenue"}, "'revenue' is not one of"),
        (
            sales({f"Region {i}": 10 + 10 * i for i in range(6)}),
            {},
            "6 series",
        ),
    ],
    ids=["repeated rows", "unknown field", "too many series"],
)
def test_lines_refuse_data_they_cannot_draw(
    data: pd.DataFrame, fields: dict[str, str], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        gestalt.lines(data, **({"x": "month", "y": "sales", "series": "region"} | fields))
