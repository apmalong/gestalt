import re
from typing import Any

import altair as alt
import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt.palettes import CONTEXT_GRAY, categorical, highlight

SERIES = pd.DataFrame(
    [
        {"region": r, "x": x, "y": x * (i + 1)}
        for i, r in enumerate(["A", "East", "Z"])
        for x in range(3)
    ]
)


def _lines() -> alt.Chart:
    chart: alt.Chart = alt.Chart(SERIES).mark_line().encode(x="x:Q", y="y:Q", color="region:N")
    return chart


def _layers(chart: alt.LayerChart) -> list[dict[str, Any]]:
    layers: list[dict[str, Any]] = chart.to_dict()["layer"]
    return layers


def test_focus_draws_the_rest_thin_and_gray_and_the_focus_thick_in_the_highlight() -> None:
    gestalt.use_theme()

    context, focused = _layers(gestalt.focus(_lines(), "region", "East"))

    assert (context["mark"]["strokeWidth"], context["encoding"]["color"]) == (
        1.5,
        {"value": CONTEXT_GRAY},
    )
    assert focused["mark"]["strokeWidth"] == 2.5
    assert focused["encoding"]["color"]["scale"] == {"domain": ["East"], "range": [highlight()]}


def test_the_focus_series_is_drawn_last() -> None:
    gestalt.use_theme()

    svg = vlc.vegalite_to_svg(gestalt.focus(_lines(), "region", "East").to_dict())

    lines = re.findall(r'aria-roledescription="line mark"[^>]*stroke="(#[0-9a-fA-F]{6})"', svg)
    assert lines == [CONTEXT_GRAY, CONTEXT_GRAY, highlight()]


@pytest.mark.parametrize(
    ("chart", "named"),
    [
        (alt.Chart(SERIES).mark_rect().encode(x="region:N", y="y:Q"), "rect"),
        (alt.layer(_lines(), _lines()), "LayerChart"),
        (_lines().facet(row="region:N"), "FacetChart"),
        (_lines().encode(column="region:N"), "column"),
    ],
)
def test_focus_refuses_charts_it_cannot_rebuild_as_layers(chart: Any, named: str) -> None:
    with pytest.raises(ValueError, match=named):
        gestalt.focus(chart, "region", "East")


def test_focus_on_dark_uses_the_dark_highlight() -> None:
    gestalt.use_theme(dark=True)

    _, focused = _layers(gestalt.focus(_lines(), "region", "East"))

    assert focused["encoding"]["color"]["scale"]["range"] == [highlight(dark=True)]


def test_the_focus_legend_keeps_the_charts_own_title() -> None:
    gestalt.use_theme()
    chart = _lines().encode(color=alt.Color("region:N", title="Sales region"))

    _, focused = _layers(gestalt.focus(chart, "region", "East"))

    assert focused["encoding"]["color"]["title"] == "Sales region"


def test_the_context_keeps_the_charts_own_detail_split() -> None:
    gestalt.use_theme()
    chart = _lines().encode(detail="store:N")

    context, _ = _layers(gestalt.focus(chart, "region", "East"))

    fields = [d["field"] for d in context["encoding"]["detail"]]
    assert fields == ["store", "region"]


def test_several_focus_values_take_the_categorical_colors_in_the_order_given() -> None:
    gestalt.use_theme()

    _, focused = _layers(gestalt.focus(_lines(), "region", ["Z", "East"]))

    assert focused["encoding"]["color"]["scale"] == {
        "domain": ["Z", "East"],
        "range": list(categorical().colors[:2]),
    }


def test_numpy_focus_values_work_like_python_values() -> None:
    gestalt.use_theme()
    chart = alt.Chart(SERIES).mark_line().encode(x="region:N", y="y:Q", color="x:N")

    _, focused = _layers(gestalt.focus(chart, "x", SERIES["x"].unique()[1]))

    assert focused["encoding"]["color"]["scale"]["domain"] == [1]


def test_repeated_focus_values_are_refused() -> None:
    with pytest.raises(ValueError, match="distinct"):
        gestalt.focus(_lines(), "region", ["East", "East"])


def test_more_focus_values_than_categorical_colors_is_refused() -> None:
    gestalt.use_theme()
    six = ["A", "B", "C", "D", "E", "F"]  # the light categorical palette has five colors

    with pytest.raises(ValueError, match="5 colors"):
        gestalt.focus(_lines(), "region", six)


@pytest.mark.parametrize(
    "chart",
    [
        alt.Chart(SERIES).mark_point().encode(x="x:Q", y="y:Q", color="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="region:N", y="sum(y):Q", color="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="x:O", y=alt.Y("y:Q", stack=None), color="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="x:Q", x2="y:Q", y="region:N", color="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="x:O", y="region:N", color="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="x:O", xOffset="region:N", y="y:Q", color="region:N"),
    ],
    ids=[
        "points",
        "one bar per region",
        "overlapping bars",
        "range bars",
        "both axes discrete",
        "grouped bars",
    ],
)
def test_points_and_unstacked_bars_keep_their_size_with_the_focus_on_top(chart: Any) -> None:
    gestalt.use_theme()

    context, focused = _layers(gestalt.focus(chart, "region", "East"))

    assert "strokeWidth" not in context["mark"] and "strokeWidth" not in focused["mark"]
    assert focused["encoding"]["color"]["scale"]["domain"] == ["East"]


@pytest.mark.parametrize(
    "chart",
    [
        alt.Chart(SERIES).mark_bar().encode(x="x:O", y="y:Q", color="region:N"),
        alt.Chart(SERIES)
        .mark_bar()
        .encode(x="x:O", y=alt.Y("y:Q", stack="normalize"), color="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="x:O", y="y:Q", fill="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="x:O", y="y:Q"),
        alt.Chart(SERIES).mark_bar().encode(x=alt.X("x:O", stack=None), y="y:Q", color="region:N"),
        alt.Chart(SERIES).mark_bar().encode(x="x:O", xOffset="region:N", y="y:Q", color="store:N"),
    ],
    ids=[
        "stacked by default",
        "normalized",
        "split by fill",
        "rows share a bar",
        "stack=None on x",
        "grouped bars split again",
    ],
)
def test_stacked_bars_are_refused(chart: Any) -> None:
    with pytest.raises(ValueError, match="stacked"):
        gestalt.focus(chart, "region", "East")


def test_the_stacked_bar_refusal_says_how_to_unstack() -> None:
    chart = alt.Chart(SERIES).mark_bar().encode(x="x:O", y="y:Q")

    with pytest.raises(ValueError, match=r"aggregate.*stack=None"):
        gestalt.focus(chart, "region", "East")


@pytest.mark.parametrize(
    ("chart", "role"),
    [
        (alt.Chart(SERIES).mark_point().encode(x="x:Q", y="y:Q", color="region:N"), "point"),
        (alt.Chart(SERIES).mark_bar().encode(x="region:N", y="sum(y):Q", color="region:N"), "bar"),
    ],
    ids=["points", "bars"],
)
def test_points_and_bars_draw_the_focus_last(chart: Any, role: str) -> None:
    gestalt.use_theme()

    svg = vlc.vegalite_to_svg(gestalt.focus(chart, "region", "East").to_dict())

    marks = re.findall(
        rf'aria-roledescription="{role}"[^>]*?(?:fill|stroke)="(#[0-9a-fA-F]{{6}})"', svg
    )
    first_focus = marks.index(highlight())
    assert set(marks[:first_focus]) == {CONTEXT_GRAY} and set(marks[first_focus:]) == {highlight()}


def test_an_area_chart_is_refused() -> None:
    chart = alt.Chart(SERIES).mark_area().encode(x="x:Q", y="y:Q", color="region:N")

    with pytest.raises(ValueError, match="area"):
        gestalt.focus(chart, "region", "East")


def _params(chart: alt.LayerChart) -> list[dict[str, Any]]:
    params: list[dict[str, Any]] = chart.to_dict()["params"]
    return params


def _line_strokes(chart: alt.LayerChart) -> list[str]:
    svg = vlc.vegalite_to_svg(chart.to_dict())
    return re.findall(r'aria-roledescription="line mark"[^>]*stroke="(#[0-9a-fA-F]{6})"', svg)


def test_hover_focus_selects_the_nearest_line_on_pointerover() -> None:
    gestalt.use_theme()

    (param,) = _params(gestalt.focus(_lines(), "region", on="hover"))

    assert param["select"]["on"] == "pointerover"
    assert (param["select"]["fields"], param["select"]["nearest"]) == (["region"], True)


def test_hover_focus_on_points_selects_the_mark_under_the_pointer() -> None:
    gestalt.use_theme()
    points = alt.Chart(SERIES).mark_point().encode(x="x:Q", y="y:Q", color="region:N")

    (param,) = _params(gestalt.focus(points, "region", on="hover"))

    assert param["select"]["on"] == "pointerover"
    assert not param["select"].get("nearest", False)


def test_hover_focus_draws_the_hovered_series_on_top() -> None:
    gestalt.use_theme()
    chart = gestalt.focus(_lines(), "region", on="hover")

    (param,) = _params(chart)
    selected = {"filter": {"param": param["name"], "empty": False}}
    drawn = [layer for layer in _layers(chart) if layer["mark"].get("opacity") != 0]
    top = drawn[-1]

    assert selected in top["transform"]

    assert (top["mark"]["strokeWidth"], top["encoding"]["color"]) == (2.5, {"value": highlight()})


def test_hover_focus_starts_with_the_given_values_in_focus() -> None:
    gestalt.use_theme()

    strokes = _line_strokes(gestalt.focus(_lines(), "region", "East", on="hover"))

    assert strokes == [CONTEXT_GRAY, CONTEXT_GRAY, CONTEXT_GRAY, highlight()]


def test_hover_focus_without_values_starts_with_every_series_in_its_categorical_color() -> None:
    gestalt.use_theme()

    strokes = _line_strokes(gestalt.focus(_lines(), "region", on="hover"))

    assert strokes[-3:] == list(categorical().colors[:3])


def test_static_focus_needs_values() -> None:
    with pytest.raises(ValueError, match="values"):
        gestalt.focus(_lines(), "region")


def test_focus_refuses_an_unknown_trigger() -> None:
    with pytest.raises(ValueError, match="click"):
        gestalt.focus(_lines(), "region", "East", on="click")  # type: ignore[arg-type]


def test_hover_focus_fades_the_starting_legend_while_a_series_is_hovered() -> None:
    gestalt.use_theme()
    chart = gestalt.focus(_lines(), "region", "East", on="hover")

    (param,) = _params(chart)
    (legend,) = [
        layer["encoding"]["color"]["legend"]
        for layer in _layers(chart)
        if "legend" in layer["encoding"].get("color", {})
    ]

    hovering = f'length(data("{param["name"]}_store"))'
    assert (
        legend["symbolOpacity"]
        == legend["labelOpacity"]
        == legend["titleOpacity"]
        == {"expr": f"{hovering} ? 0 : 1"}
    )


def test_a_tap_keeps_its_focus_when_the_finger_lifts() -> None:
    gestalt.use_theme()

    (param,) = _params(gestalt.focus(_lines(), "region", on="hover"))

    assert param["select"]["clear"] == "pointerout[event.pointerType !== 'touch']"
