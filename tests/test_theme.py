import re
from typing import Any

import altair as alt
import pandas as pd
import pytest
import vl_convert as vlc

import gestalt
from gestalt import layout
from gestalt.palettes import CONTEXT_GRAY, categorical, diverging, sequential
from gestalt.theme import INK


def test_the_theme_removes_non_data_ink() -> None:
    gestalt.use_theme()
    chart = alt.Chart(pd.DataFrame({"x": [1, 2], "y": [3, 4]})).mark_line().encode(x="x", y="y")

    config = chart.to_dict()["config"]

    assert config["view"]["stroke"] is None
    assert config["axis"]["grid"] is False
    assert config["axis"]["ticks"] is False


@pytest.mark.parametrize("dark", [False, True])
def test_the_theme_renders_to_svg_on_each_background(dark: bool) -> None:
    gestalt.use_theme(dark=dark)
    chart = alt.Chart(pd.DataFrame({"x": [1, 2], "y": [3, 4]})).mark_line().encode(x="x", y="y")

    assert vlc.vegalite_to_svg(chart.to_dict()).startswith("<svg")


def test_the_theme_colors_categories_with_the_categorical_palette() -> None:
    gestalt.use_theme()
    chart = (
        alt.Chart(pd.DataFrame({"x": [1, 2], "c": ["a", "b"]}))
        .mark_point()
        .encode(x="x", color="c")
    )

    assert chart.to_dict()["config"]["range"]["category"] == list(categorical().colors)


def test_the_theme_colors_quantities_with_the_ramps() -> None:
    gestalt.use_theme()
    chart = alt.Chart(pd.DataFrame({"x": [1, 2]})).mark_point().encode(x="x", color="x")

    ranges = chart.to_dict()["config"]["range"]

    assert (ranges["ramp"], ranges["diverging"]) == (
        list(sequential().colors),
        list(diverging().colors),
    )


def _config(dark: bool) -> dict[str, Any]:
    gestalt.use_theme(dark=dark)
    chart = alt.Chart(pd.DataFrame({"x": [1, 2]})).mark_point().encode(x="x")
    config: dict[str, Any] = chart.to_dict()["config"]
    return config


def test_the_dark_theme_draws_light_ink_on_a_dark_background() -> None:
    config = _config(dark=True)

    assert (config["background"], config["title"]["color"], config["axis"]["labelColor"]) == (
        "#1e1e1e",
        "#e0e0e0",
        CONTEXT_GRAY,
    )


def test_the_dark_theme_colors_with_the_dark_palettes() -> None:
    ranges = _config(dark=True)["range"]

    assert (ranges["category"], ranges["ramp"], ranges["diverging"]) == (
        list(categorical(dark=True).colors),
        list(sequential(dark=True).colors),
        list(diverging(dark=True).colors),
    )


@pytest.mark.parametrize("dark", [False, True])
def test_ordinal_levels_are_sampled_across_the_sequential_ramp(dark: bool) -> None:
    assert _config(dark)["range"]["ordinal"] == {"scheme": list(sequential(dark).colors)}


@pytest.mark.parametrize("dark", [False, True])
def test_a_heatmap_is_colored_with_the_sequential_ramp(dark: bool) -> None:
    # Vega-Lite colors quantitative rect marks from range.heatmap, not range.ramp.
    gestalt.use_theme(dark=dark)
    chart = (
        alt.Chart(pd.DataFrame({"x": ["low", "high"], "v": [1, 9]}))
        .mark_rect()
        .encode(x=alt.X("x:N", sort=None), color="v:Q")
    )

    svg = vlc.vegalite_to_svg(chart.to_dict())
    fills = re.findall(r'fill="(rgb\([^)]+\)|#[0-9a-f]{6})"', svg.split("mark-rect")[1])[:2]

    ramp = sequential(dark).colors
    assert [_hex(f) for f in fills] == [ramp[0], ramp[-1]]


def _hex(fill: str) -> str:
    if fill.startswith("#"):
        return fill
    r, g, b = (int(n) for n in re.findall(r"\d+", fill))
    return f"#{r:02x}{g:02x}{b:02x}"


@pytest.mark.parametrize("dark", [False, True])
def test_a_facet_names_its_panels_in_ink_at_the_start_and_its_field_in_context_gray(
    dark: bool,
) -> None:
    gestalt.use_theme(dark=dark)
    data = pd.DataFrame(
        {"x": [1, 2, 1, 2], "y": [3, 4, 5, 6], "region": ["East"] * 2 + ["West"] * 2}
    )
    chart = alt.Chart(data).mark_line().encode(x="x", y="y").facet(column="region")

    svg = vlc.vegalite_to_svg(chart.to_dict())

    def drawn(text: str) -> str:
        found = re.search(rf"<text ([^>]*)>{text}</text>", svg)
        assert found is not None, text
        return found.group(1)

    ink = INK["dark" if dark else "light"]
    assert f'fill="{ink}"' in drawn("East")
    assert 'text-anchor="start"' in drawn("East")
    assert f'fill="{CONTEXT_GRAY}"' in drawn("region")
    assert 'font-weight="bold"' not in drawn("region")


def test_a_row_facet_names_each_row_across_at_its_top() -> None:
    gestalt.use_theme(dark=True)
    regions = ["East"] * 2 + ["North"] * 2 + ["West"] * 2
    data = pd.DataFrame({"x": [1, 2] * 3, "y": [1, 3, 2, 2, 3, 1], "region": regions})
    chart = alt.Chart(data).mark_line().encode(x="x", y="y").facet(row="region")

    root = layout.scene(chart.to_dict())
    rows = [panel.box for panel in layout.panels(root)]
    names = sorted(
        (f.box for f in layout.furniture(root) if f.role == "header-label"), key=lambda b: b.y1
    )

    assert len(names) == len(rows) == 3
    assert all(name.x2 - name.x1 > name.y2 - name.y1 for name in names)  # reads across
    assert all(abs(name.y1 - row.y1) <= 1 for name, row in zip(names, rows, strict=True))
    assert gestalt.check(chart, widths=[390]) == []


@pytest.mark.parametrize("dark", [False, True])
def test_a_text_mark_is_drawn_in_ink(dark: bool) -> None:
    gestalt.use_theme(dark=dark)
    data = pd.DataFrame({"x": [1, 2], "y": [3, 4], "note": ["low", "high"]})
    chart = alt.Chart(data).mark_text().encode(x="x", y="y", text="note")

    svg = vlc.vegalite_to_svg(chart.to_dict())

    ink = INK["dark" if dark else "light"]
    assert re.findall(r'fill="(#\w+)"[^>]*>(?:low|high)<', svg) == [ink, ink]
