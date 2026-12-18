import importlib.util
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import pytest

import gestalt
from gestalt.theme import SPACING, theme_config

# Vega-Lite properties that set a distance between two things the chart draws.
SPACING_KEYS = {
    "labelPadding", "titlePadding", "offset", "spacing", "dx", "dy",
    "labelOffset", "rowPadding", "columnPadding", "symbolOffset",
}  # fmt: skip


def spacings(spec: Any) -> Iterator[tuple[str, float]]:
    if isinstance(spec, dict):
        for key, value in spec.items():
            if key in SPACING_KEYS and isinstance(value, int | float):
                yield key, value
            yield from spacings(value)
    elif isinstance(spec, list):
        for value in spec:
            yield from spacings(value)


def bullets() -> alt.FacetChart:
    rows = [
        {"kpi": "a", "v": 5, "t": 6, "r1": 3, "r2": 8},
        {"kpi": "b", "v": 2, "t": 3, "r1": 2, "r2": 4},
    ]
    return gestalt.bullet(
        pd.DataFrame(rows), label="kpi", value="v", target="t", ranges=["r1", "r2"]
    )


def sparklines() -> alt.LayerChart | alt.FacetChart:
    rows = pd.DataFrame({"d": [1, 2, 1, 2], "v": [3, 4, 5, 1], "s": ["a", "a", "b", "b"]})
    return gestalt.sparkline(rows, x="d", y="v", by="s", label=True)


@pytest.mark.parametrize("dark", [False, True])
def test_every_spacing_gestalt_sets_is_on_the_spacing_scale(dark: bool) -> None:
    gestalt.use_theme(dark=dark)
    specs = [theme_config(dark), bullets().to_dict(), sparklines().to_dict()]

    found = [(key, value) for spec in specs for key, value in spacings(spec)]

    assert found
    assert [(k, v) for k, v in found if abs(v) not in SPACING] == []


GALLERY_SCRIPT = Path(__file__).parents[1] / "scripts" / "build_gallery.py"


def gallery() -> Any:
    spec = importlib.util.spec_from_file_location("build_gallery", GALLERY_SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("dark", [False, True])
def test_every_gallery_chart_passes_the_layout_check(dark: bool) -> None:
    page = gallery()
    gestalt.use_theme(dark=dark)

    problems = {
        name: gestalt.check(make(), widths=page.LAYOUT_WIDTHS)
        for name, make in page.GALLERY.items()
    }

    assert {name: found for name, found in problems.items() if found} == {}
