import re
from typing import Any

import altair as alt
import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt.palettes import CONTEXT_GRAY, highlight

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
        (alt.Chart(SERIES).mark_bar().encode(x="region:N", y="y:Q"), "bar"),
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
