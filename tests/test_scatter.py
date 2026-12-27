import re
from typing import Any

import pandas as pd
import pytest

import gestalt
import gestalt.layout
from gestalt.palettes import CONTEXT_GRAY, categorical, highlight

WIDTHS = [390, 1280]

CARS = pd.DataFrame(
    {
        "weight": [1.6, 2.1, 2.4, 2.9, 3.3, 3.8, 4.4],
        "mpg": [38.0, 33.5, 31.0, 26.0, 22.5, 19.0, 15.5],
    }
)


def layers(chart: Any) -> list[dict[str, Any]]:
    """The layers of a chart, or of one panel's spec."""
    spec = chart if isinstance(chart, dict) else chart.to_dict()
    found: list[dict[str, Any]] = spec.get("layer", [spec])
    return found


def points(chart: Any) -> dict[str, Any]:
    """The layer that draws the points."""
    return next(layer for layer in layers(chart) if layer["mark"]["type"] == "point")


def test_points_are_open_circles_on_scales_spanning_the_data_with_a_range_frame_on_each_axis(
    dark: bool,
) -> None:
    chart = gestalt.scatter(CARS, x="weight", y="mpg")

    drawn = points(chart)
    assert drawn["mark"]["filled"] is False
    assert drawn["mark"]["shape"] == "circle"
    for channel in ("x", "y"):
        scale, axis = drawn["encoding"][channel]["scale"], drawn["encoding"][channel]["axis"]
        assert (scale["zero"], scale["nice"], axis["domain"]) == (False, False, False)
    frames = [
        layer["name"]
        for layer in layers(chart)
        if layer.get("name", "").startswith("gestalt_range_frame")
    ]
    assert sorted(frames) == ["gestalt_range_frame_x", "gestalt_range_frame_y"]
    assert gestalt.check(chart, widths=WIDTHS) == []


DATED = pd.DataFrame(
    {"month": pd.date_range("2026-01-01", periods=3, freq="MS"), "sales": [1, 2, 3]}
)


@pytest.mark.parametrize(
    ("data", "fields", "message"),
    [
        (
            DATED,
            {"x": "month", "y": "sales"},
            "scatter() places points by two quantities: 'month' holds dates; use lines().",
        ),
        (
            pd.DataFrame({"city": ["Oslo", "Lima"], "rating": [3.0, 7.0]}),
            {"x": "city", "y": "rating"},
            "scatter() draws 'city' as a quantity: its column holds str; convert it to numbers.",
        ),
        (
            CARS,
            {"x": "weight", "y": "mpg", "highlight": "heavy"},
            "scatter() puts a series in Focus: highlight= was given without series=; pass series=.",
        ),
    ],
    ids=["dates", "names", "highlight-without-series"],
)
def test_data_scatter_cannot_draw_is_refused_with_the_rule_it_breaks(
    data: pd.DataFrame, fields: dict[str, Any], message: str
) -> None:
    gestalt.use_theme()

    with pytest.raises(gestalt.GestaltError, match=re.escape(message)):
        gestalt.scatter(data, **fields)


ORIGINS = CARS.assign(origin=["Japan", "Japan", "Europe", "Europe", "USA", "USA", "USA"])


def test_each_series_takes_a_color_named_by_a_legend_above_in_the_order_of_the_data(
    dark: bool,
) -> None:
    chart = gestalt.scatter(ORIGINS, x="weight", y="mpg", series="origin")

    color = points(chart)["encoding"]["color"]
    colors = categorical(dark).colors
    assert color["scale"] == {"domain": ["Japan", "Europe", "USA"], "range": list(colors[:3])}
    assert (color["legend"]["orient"], color["legend"]["values"]) == (
        "top",
        ["Japan", "Europe", "USA"],
    )
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_highlight_puts_series_in_focus_and_the_rest_in_context_gray() -> None:
    gestalt.use_theme()

    chart = gestalt.scatter(ORIGINS, x="weight", y="mpg", series="origin", highlight="USA")

    color = points(chart)["encoding"]["color"]
    assert color["scale"]["range"] == [CONTEXT_GRAY, CONTEXT_GRAY, highlight(False)]
    assert color["legend"]["values"] == ["USA"]


def many_series(count: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "batch": [f"B{i}" for i in range(count) for _ in range(3)],
            "weight": [float(i + j) for i in range(count) for j in range(3)],
            "mpg": [float(30 - i - 2 * j) for i in range(count) for j in range(3)],
        }
    )


def test_more_series_than_colors_fall_back_to_small_multiples_each_with_its_frame(
    dark: bool,
) -> None:
    advice = (
        "palette. gestalt drew small multiples instead; pass small_multiples=True to ask for "
        "this, or draw fewer series."
    )
    with pytest.warns(gestalt.FallbackWarning, match=re.escape(advice) + "$"):
        chart = gestalt.scatter(many_series(8), x="weight", y="mpg", series="batch")

    panels = chart.to_dict()["vconcat"]
    assert [p["title"]["text"] for p in panels] == [f"B{i}" for i in range(8)]
    assert all(
        sum(layer.get("name", "").startswith("gestalt_range_frame") for layer in layers(p)) == 2
        for p in panels
    )
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_focus_of_more_series_than_colors_is_refused() -> None:
    gestalt.use_theme()
    focus = [f"B{i}" for i in range(6)]

    with pytest.raises(gestalt.GestaltError, match="highlight fewer"):
        gestalt.scatter(many_series(8), x="weight", y="mpg", series="batch", highlight=focus)


def test_small_multiples_draw_one_titled_panel_per_series_on_shared_scales(dark: bool) -> None:
    chart = gestalt.scatter(ORIGINS, x="weight", y="mpg", series="origin", small_multiples=True)

    spec = chart.to_dict()
    assert [p["title"]["text"] for p in spec["vconcat"]] == ["Japan", "Europe", "USA"]
    assert spec["resolve"]["scale"] == {"x": "shared", "y": "shared"}
    assert gestalt.check(chart, widths=WIDTHS) == []


def axis_labels(chart: Any, width: int) -> list[float]:
    """The values of the axis labels the reader sees, drawn at ``width``."""
    root = gestalt.layout.scene(gestalt.layout.at_width(chart.to_dict(), width))
    found: list[float] = []

    def walk(mark: dict[str, Any]) -> None:
        for item in mark.get("items", []):
            if mark.get("role") == "axis-label" and item.get("text"):
                found.append(float(str(item["text"]).replace(",", "")))
            for child in item.get("items", []):
                walk(child)

    walk(root)
    return found


def test_the_axes_label_only_values_inside_the_data_range() -> None:
    # Padding widens the scale past 1.15 and 9.85, where Vega would put ticks at 1 and 10.
    gestalt.use_theme()
    spread = pd.DataFrame({"a": [1.15, 3.0, 6.5, 9.85], "b": [1.15, 4.0, 2.0, 9.85]})

    chart = gestalt.scatter(spread, x="a", y="b")

    for width in WIDTHS:
        shown = axis_labels(chart, width)
        assert shown
        assert all(1.15 <= value <= 9.85 for value in shown), shown


@pytest.mark.parametrize(
    ("heights", "reason"),
    [
        ([float("nan")] * 3, "'height' holds no values"),
        ([1.0, 2.0, float("inf")], "'height' holds an infinity"),
    ],
)
def test_scatter_refuses_a_column_it_cannot_place_points_by(
    heights: list[float], reason: str
) -> None:
    data = pd.DataFrame({"weight": [1.0, 2.0, 3.0], "height": heights})

    with pytest.raises(gestalt.GestaltError, match=reason):
        gestalt.scatter(data, x="weight", y="height")


def test_scatter_refuses_a_panel_for_a_series_with_no_values() -> None:
    data = pd.DataFrame(
        {
            "weight": [1.0, 2.0, 3.0, 4.0],
            "height": [5.0, 3.0, None, None],
            "kind": ["cat", "cat", "dog", "dog"],
        }
    )

    with pytest.raises(gestalt.GestaltError, match="dog has no values; drop it from the data"):
        gestalt.scatter(data, x="weight", y="height", series="kind", small_multiples=True)
