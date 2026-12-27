import re
from collections.abc import Callable, Mapping
from typing import Any

import altair as alt
import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt import layout
from gestalt.palettes import CONTEXT_GRAY, highlight
from gestalt.theme import INK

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

    assert [layer["mark"]["type"] for layer in chart.to_dict()["layer"]] == ["line"]
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_numeric_axes_span_the_data_rather_than_zero() -> None:
    years = pd.DataFrame({"year": [2025, 2026, 2027], "sales": [90, 95, 99]})

    drawn = gestalt.lines(years, x="year", y="sales").to_dict()["layer"][0]

    assert drawn["encoding"]["x"]["scale"] == {"zero": False}
    assert drawn["encoding"]["y"]["scale"] == {"zero": False}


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


def close_ends() -> pd.DataFrame:
    """Five lines that start apart and end within half a unit: no name can sit nearer its own
    line, so ``lines`` falls back to a legend."""
    starts = {"Central": 90, "West": 70, "South": 50, "North": 30, "East": 10}
    return pd.DataFrame(
        [
            {"month": month, "region": region, "sales": value}
            for i, (region, start) in enumerate(starts.items())
            for month, value in zip(MONTHS[:2], (start, 50 + 0.1 * (4 - i)), strict=True)
        ]
    )


def one_line() -> alt.LayerChart | alt.VConcatChart:
    north = sales()
    return gestalt.lines(north[north.region == "North"], x="month", y="sales")


def a_legend() -> alt.LayerChart | alt.VConcatChart:
    with pytest.warns(gestalt.FallbackWarning, match="drew a legend instead"):
        return gestalt.lines(close_ends(), x="month", y="sales", series="region")


def test_names_that_cannot_be_told_apart_at_the_line_ends_fall_back_to_a_sorted_legend() -> None:
    chart = a_legend()

    color = chart.to_dict()["layer"][0]["encoding"]["color"]
    assert color["scale"]["domain"] == ["Central", "West", "South", "North", "East"]
    assert gestalt.check(chart, widths=WIDTHS) == []


@pytest.mark.parametrize(
    ("data", "fields", "message"),
    [
        (pd.concat([sales(), sales()]), {}, "aggregate first"),
        (sales(), {"y": "revenue"}, "'revenue' is not one; pick from"),
    ],
    ids=["repeated rows", "unknown field"],
)
def test_lines_refuse_data_they_cannot_draw(
    data: pd.DataFrame, fields: dict[str, str], message: str
) -> None:
    with pytest.raises(gestalt.GestaltError, match=message):
        given: dict[str, Any] = {"x": "month", "y": "sales", "series": "region"} | fields
        gestalt.lines(data, **given)


def name_colors(chart: Any) -> dict[str, str]:
    """Each series' name color, from the scale of the chart's text layer."""
    names = next(layer for layer in chart.to_dict()["layer"] if layer["mark"]["type"] == "text")
    scale = names["encoding"]["color"]["scale"]
    return dict(zip(scale["domain"], scale["range"], strict=True))


def test_a_highlight_draws_its_series_on_top_in_color_and_the_rest_in_gray(dark: bool) -> None:
    chart = gestalt.lines(sales(), x="month", y="sales", series="region", highlight="East")

    context, focused, _ = chart.to_dict()["layer"]
    assert context["encoding"]["color"] == {"value": CONTEXT_GRAY}
    assert focused["encoding"]["color"]["scale"]["range"] == [highlight(dark)]
    colors = name_colors(chart)
    context_names = {colors[name] for name in ENDS if name != "East"}
    assert len(context_names) == 1 and colors["East"] not in context_names
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_several_highlights_take_one_color_each() -> None:
    chart = gestalt.lines(
        sales(), x="month", y="sales", series="region", highlight=["West", "East"]
    )

    focused = chart.to_dict()["layer"][1]
    assert len(set(focused["encoding"]["color"]["scale"]["range"])) == 2


def test_a_highlight_lets_more_series_than_colors_be_drawn_as_context() -> None:
    many = sales({f"Region {i}": 10 + 11 * i for i in range(8)})

    chart = gestalt.lines(many, x="month", y="sales", series="region", highlight="Region 3")

    assert gestalt.check(chart, widths=WIDTHS) == []


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"series": "region", "highlight": "Atlantis"}, "'Atlantis' is not one of"),
        ({"highlight": "East"}, "highlight= was given without series="),
        ({"series": "region", "highlight": []}, "the list is empty"),
    ],
    ids=["not a series", "no series", "empty"],
)
def test_a_highlight_that_names_no_series_is_refused(fields: dict[str, Any], message: str) -> None:
    with pytest.raises(gestalt.GestaltError, match=message):
        gestalt.lines(sales(), x="month", y="sales", **fields)


def test_a_highlighted_line_is_drawn_over_the_gray_ones() -> None:
    gestalt.use_theme()
    chart = gestalt.lines(sales(), x="month", y="sales", series="region", highlight="East")

    svg = vlc.vegalite_to_svg(chart.to_dict())

    strokes = re.findall(r'aria-roledescription="line mark"[^>]*stroke="(#[0-9a-fA-F]{6})"', svg)
    assert strokes[-1].lower() == highlight().lower()
    assert {s.lower() for s in strokes[:-1]} == {CONTEXT_GRAY.lower()}


def test_a_highlighted_chart_falls_back_to_a_legend_for_its_focus() -> None:
    # Three lines that start apart and end together: their names cannot be told apart.
    close = pd.DataFrame(
        [
            {"month": month, "region": region, "sales": value}
            for region, start in {"A": 90, "B": 50, "C": 10}.items()
            for month, value in zip(MONTHS[:2], (start, 50), strict=True)
        ]
    )

    with pytest.warns(gestalt.FallbackWarning, match="drew a legend instead"):
        chart = gestalt.lines(close, x="month", y="sales", series="region", highlight="A")

    assert gestalt.check(chart, widths=WIDTHS) == []


def rows(chart: Any) -> list[dict[str, Any]]:
    """The rows of a small-multiples chart, top to bottom."""
    found: list[dict[str, Any]] = chart.to_dict()["vconcat"]
    return found


def dots(svg: str) -> list[tuple[float, str]]:
    """Each dot drawn, as its x position and fill."""
    found = re.findall(
        r'aria-roledescription="point"[^>]*?transform="translate\(([-\d.]+),[^"]*"[^>]*?'
        r'fill="(#[0-9a-fA-F]{6})"',
        svg,
    )
    return [(float(x), fill.lower()) for x, fill in found]


def test_small_multiples_draw_one_row_per_series_on_shared_scales(dark: bool) -> None:
    chart = gestalt.lines(sales(), x="month", y="sales", series="region", small_multiples=True)

    spec = chart.to_dict()
    names = [row["layer"][0]["encoding"]["y"]["axis"]["title"] for row in rows(chart)]
    assert names == ["Central", "West", "South", "North", "East"]  # in the order the lines end
    assert spec["resolve"]["scale"] == {"x": "shared", "y": "shared"}
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_each_row_dots_its_last_value_in_the_highlight_and_its_extremes_in_ink() -> None:
    gestalt.use_theme()
    one = sales({"East": 10}).assign(sales=[3.0, 2.0, 1.0, 4.0, 6.0, 5.0])

    svg = vlc.vegalite_to_svg(
        gestalt.lines(one, x="month", y="sales", small_multiples=True).to_dict()
    )

    drawn = dots(svg)
    assert sorted(fill for _, fill in drawn) == sorted([highlight().lower(), *[INK["light"]] * 2])
    assert max(drawn)[1] == highlight().lower()  # the last value is the rightmost dot


def test_a_highlighted_row_draws_its_line_in_the_highlight() -> None:
    gestalt.use_theme()

    chart = gestalt.lines(
        sales(), x="month", y="sales", series="region", highlight="East", small_multiples=True
    )

    line_colors = {
        row["layer"][0]["encoding"]["y"]["axis"]["title"]: row["layer"][0]["mark"]["color"]
        for row in rows(chart)
    }
    assert line_colors["East"] == highlight()
    assert {line_colors[name] for name in ENDS if name != "East"} == {CONTEXT_GRAY}


def test_small_multiples_without_a_series_draw_a_single_row() -> None:
    gestalt.use_theme()

    chart = gestalt.lines(sales({"East": 10}), x="month", y="sales", small_multiples=True)

    assert len(rows(chart)) == 1
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_series_with_no_values_is_refused() -> None:
    empty = sales().assign(sales=lambda d: d["sales"].where(d["region"] != "East"))

    with pytest.raises(gestalt.GestaltError, match="East has no values"):
        gestalt.lines(empty, x="month", y="sales", series="region", small_multiples=True)


@pytest.mark.parametrize("small_multiples", [False, True], ids=["lines", "small multiples"])
def test_more_highlights_than_colors_are_refused(small_multiples: bool) -> None:
    gestalt.use_theme()
    many = sales({f"Region {i}": 10 + 11 * i for i in range(8)})

    with pytest.raises(gestalt.GestaltError, match="highlight fewer"):
        gestalt.lines(
            many,
            x="month",
            y="sales",
            series="region",
            highlight=[f"Region {i}" for i in range(6)],
            small_multiples=small_multiples,
        )


def test_more_series_than_colors_fall_back_to_small_multiples(dark: bool) -> None:
    colors = 6 if dark else 5
    many = sales({f"Region {i}": 10 + 11 * i for i in range(8)})

    with pytest.warns(gestalt.FallbackWarning) as warned:
        chart = gestalt.lines(many, x="month", y="sales", series="region")

    assert str(warned[0].message) == (
        f"lines() tells series apart by color: 8 series is more than the {colors} "
        f"colors of the {'dark' if dark else 'light'} palette. gestalt drew small multiples "
        "instead; pass small_multiples=True to ask for this, or draw fewer series."
    )
    assert warned[0].filename == __file__  # reported at the caller's line
    assert len(rows(chart)) == 8
    assert gestalt.check(chart, widths=WIDTHS) == []


@pytest.mark.parametrize("drawn", [one_line, a_legend], ids=["one line", "legend"])
def test_lines_take_a_layer_of_your_own_with_plus(
    drawn: Callable[[], alt.LayerChart | alt.VConcatChart],
) -> None:
    chart = drawn()
    rule = alt.Chart(pd.DataFrame({"sales": [20]})).mark_rule().encode(y="sales")

    spec = (chart + rule).to_dict()

    assert len(spec["layer"]) == len(chart.to_dict()["layer"]) + 1
    assert spec["layer"][-1]["mark"] == {"type": "rule"}
    assert "config" in spec
    assert all("config" not in layer for layer in spec["layer"])


def zigzag(series: int = 1) -> pd.DataFrame:
    """Lines that climb and fall 10 units every week for 11 weeks, so every segment has one
    steepness: arc-length banking draws such lines 11:1, at 45° (Talbot et al. 2011)."""
    return pd.DataFrame(
        [
            {"week": week, "region": f"Region {i}", "sales": 10 * ((week + i) % 2)}
            for i in range(series)
            for week in range(12)
        ]
    )


def plot_size(chart: alt.TopLevelMixin) -> tuple[float, float]:
    """The width and height in px of the plot area of ``chart`` drawn 390px wide."""
    return layout.plot_size(chart.to_dict(), 390)


BANKING = re.compile(
    r"lines\(\) draws this chart (\d+\.\d):1 at 390px, taller than the 11\.0:1 arc-length "
    r"banking suggests \(Talbot et al\. 2011\), so its slopes read steeper; to draw it wider, "
    r"lower its height: `\.properties\(height=(\d+)\)`\."
)


@pytest.mark.parametrize(
    "fields",
    [{}, {"series": "region"}, {"series": "region", "highlight": "Region 0"}],
    ids=["one line", "named lines", "highlight"],
)
def test_a_chart_drawn_too_tall_to_bank_warns_with_the_height_that_banks_it(
    fields: dict[str, Any],
) -> None:
    data = zigzag(1 if not fields else 2)

    with pytest.warns(gestalt.BankingWarning) as warned:
        chart = gestalt.lines(data, x="week", y="sales", **fields)

    found = BANKING.fullmatch(str(warned[0].message))
    assert found is not None, str(warned[0].message)
    assert warned[0].filename == __file__  # reported at the caller's line
    width, height = plot_size(chart)
    assert float(found[1]) == round(width / height, 1)
    banked_width, banked_height = plot_size(chart.properties(height=int(found[2])))
    assert banked_width / (banked_height + 1) < 11 < banked_width / (banked_height - 1)


def test_a_legend_fallback_too_tall_to_bank_gives_both_warnings() -> None:
    steep_close_ends = pd.DataFrame(
        [
            {"week": week, "region": region, "sales": value}
            for i, region in enumerate(["Central", "West", "South", "North", "East"])
            for week, value in enumerate(
                [2 * i + 80 * (week % 2) for week in range(11)] + [45 + 0.1 * i]
            )
        ]
    )

    with pytest.warns(UserWarning) as warned:
        gestalt.lines(steep_close_ends, x="week", y="sales", series="region")

    assert [w.category for w in warned] == [gestalt.FallbackWarning, gestalt.BankingWarning]


@pytest.mark.filterwarnings("error::gestalt.BankingWarning")
@pytest.mark.parametrize(
    ("data", "fields"),
    [
        (sales(), {"series": "region"}),
        (pd.DataFrame({"year": range(40), "sales": range(40)}), {}),
        (pd.DataFrame({"week": range(5), "sales": [3] * 5}), {}),
        (
            pd.DataFrame({"week": [1, 1], "region": ["A", "B"], "sales": [2, 5]}),
            {"series": "region"},
        ),
        (
            pd.DataFrame({"week": [1, 2], "region": ["A", "B"], "sales": [2, 5]}),
            {"series": "region"},
        ),
    ],
    ids=["banked", "drawn wider", "flat", "one x", "single points"],
)
def test_a_chart_drawn_wide_enough_or_without_slopes_does_not_warn(
    data: pd.DataFrame, fields: dict[str, Any]
) -> None:
    x = next(column for column in data.columns if column not in ("sales", "region"))

    gestalt.lines(data, x=x, y="sales", **fields)


@pytest.mark.parametrize(
    "places",
    [
        [f"W{week}" for week in range(12)],
        list(pd.date_range("2027-01-04", periods=12, freq="W-MON")),
    ],
    ids=["categories", "dates"],
)
def test_categories_and_evenly_spaced_dates_are_banked_by_their_place_along_x(
    places: list[Any],
) -> None:
    data = zigzag().assign(week=places)

    with pytest.warns(gestalt.BankingWarning, match=BANKING):
        gestalt.lines(data, x="week", y="sales")


BLANK = float("nan")


@pytest.mark.parametrize(
    "sales",
    [[BLANK, BLANK], [BLANK, 3.0], []],
    ids=["no sales", "no row with both", "no rows"],
)
def test_lines_refuses_data_with_no_point_to_draw(sales: list[float]) -> None:
    days = [pd.Timestamp("2026-01-01"), pd.NaT][: len(sales)]
    data = pd.DataFrame(
        {"day": pd.to_datetime(pd.Series(days)), "sales": pd.Series(sales, dtype=float)}
    )

    with pytest.raises(gestalt.GestaltError, match="no row holds a value of both"):
        gestalt.lines(data, x="day", y="sales")


def test_lines_refuses_a_series_whose_every_x_is_missing() -> None:
    days = [pd.Timestamp("2026-01-01"), pd.Timestamp("2026-01-02"), pd.NaT]
    data = pd.DataFrame({"day": days, "sales": [1.0, 2.0, 3.0], "region": ["East", "East", "West"]})

    with pytest.raises(gestalt.GestaltError, match="West has no values; drop it from the data"):
        gestalt.lines(data, x="day", y="sales", series="region")


def test_lines_draws_an_empty_table_with_a_series_as_an_empty_chart() -> None:
    empty = pd.DataFrame({"day": [], "sales": [], "region": []}, dtype=float)

    assert gestalt.lines(empty, x="day", y="sales", series="region").to_dict()["layer"]
