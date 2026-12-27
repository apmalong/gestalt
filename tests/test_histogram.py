import re
from typing import Any

import pandas as pd
import pytest

import gestalt
from gestalt.histogram import MAX_BINS, _next_nice
from gestalt.layout import FRAME
from gestalt.palettes import CONTEXT_GRAY, highlight

WIDTHS = [390, 1280]


def bins(chart: Any) -> list[tuple[float, float, int]]:
    """Each bar the chart draws, as (start, end, count), left to right."""
    spec = chart.to_dict()
    (layer,) = [layer for layer in spec["layer"] if layer["mark"]["type"] == "bar"]
    encoding = layer["encoding"]
    rows = spec["datasets"][layer.get("data", spec.get("data"))["name"]]
    start, end, count = (encoding[c]["field"] for c in ("x", "x2", "y"))
    return sorted((row[start], row[end], row[count]) for row in rows)


def test_bins_follow_freedman_diaconis_rounded_to_a_nice_step() -> None:
    gestalt.use_theme()
    # 1 to 100: an IQR of 49.5 over 100 values gives 2 * 49.5 / 100 ** (1/3) = 21.3, so 20.
    values = pd.DataFrame({"minutes": range(1, 101)})

    chart = gestalt.histogram(values, x="minutes")

    assert bins(chart) == [
        (0, 20, 19),
        (20, 40, 20),
        (40, 60, 20),
        (60, 80, 20),
        (80, 100, 20),
        (100, 120, 1),
    ]


def test_whole_numbers_take_bins_at_least_one_wide_so_the_bars_touch() -> None:
    gestalt.use_theme()
    # Freedman-Diaconis gives 0.2 here: bins narrower than the data's unit, with gaps between.
    values = pd.DataFrame({"stars": [1, 2, 2, 2, 3, 3, 3, 3, 4] * 50})

    assert bins(gestalt.histogram(values, x="stars")) == [
        (1, 2, 50),
        (2, 3, 150),
        (3, 4, 200),
        (4, 5, 50),
    ]


def test_an_outlier_widens_the_bins_rather_than_drawing_bars_too_thin_to_see() -> None:
    gestalt.use_theme()
    values = pd.DataFrame({"ms": [*range(1000), 100_000]})

    drawn = bins(gestalt.histogram(values, x="ms"))

    assert (drawn[-1][1] - drawn[0][0]) / (drawn[0][1] - drawn[0][0]) <= MAX_BINS


TRIPS = pd.DataFrame(
    {
        "minutes": [12, 15, 17, 18, 19, 21, 22, 22, 24, 25, 27, 28, 31, 33, 38, 44, 52] * 2,
        "line": ["Red"] * 17 + ["Blue"] * 17,
    }
)


def frames(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """The range-frame layers of one panel."""
    return [layer for layer in spec["layer"] if layer.get("name", "").startswith(FRAME)]


def test_bars_touch_from_zero_over_a_range_frame_spanning_the_bins_and_pass(dark: bool) -> None:
    chart = gestalt.histogram(TRIPS, x="minutes")

    drawn = bins(chart)
    assert all(end == start for (_, end, _), (start, _, _) in zip(drawn, drawn[1:], strict=False))
    spec = chart.to_dict()
    (bar,) = [layer for layer in spec["layer"] if layer["mark"]["type"] == "bar"]
    assert bar["encoding"]["y2"] == {"datum": 0}
    assert bar["encoding"]["y"]["scale"]["domain"][0] == 0
    (x_frame,) = frames(spec)
    assert x_frame["encoding"]["x"]["field"] == bar["encoding"]["x"]["field"]
    assert x_frame["encoding"]["y"] == {"value": "height"}  # along zero: the zero rule too
    assert gestalt.check(chart, widths=WIDTHS) == []


def test_a_middle_half_of_one_value_falls_back_to_sturges() -> None:
    gestalt.use_theme()
    # IQR 0: Sturges gives (9 - 1) / (log2(16) + 1) = 1.6 bins wide, so 2.
    values = pd.DataFrame({"n": [1] + [5] * 14 + [9]})

    assert [end - start for start, end, _ in bins(gestalt.histogram(values, x="n"))] == [2] * 3


@pytest.mark.parametrize("power", [-300, -13, -11, 11, 300])
def test_the_same_values_at_another_scale_draw_the_same_bins(power: int) -> None:
    gestalt.use_theme()
    values = [2.6, 3.1, 3.9, 4.2, 4.4, 4.8, 5.1, 5.3, 5.7, 6.4, 7.7]

    def scaled(by: int) -> list[tuple[float, float, int]]:
        column = pd.DataFrame({"v": [float(f"{value}e{by}") for value in values]})
        return bins(gestalt.histogram(column, x="v"))

    ones = scaled(0)
    assert len(ones) > 1
    assert scaled(power) == [
        (float(f"{start}e{power}"), float(f"{end}e{power}"), count) for start, end, count in ones
    ]


@pytest.mark.parametrize("values", [[0.3, 0.1 + 0.2], [1e15, 1e15 + 0.125], [-1.0, -1.0 + 2e-16]])
def test_values_apart_only_by_float_noise_draw_bins_with_a_width(values: list[float]) -> None:
    gestalt.use_theme()

    drawn = bins(gestalt.histogram(pd.DataFrame({"v": values * 200}), x="v"))

    assert sum(count for _, _, count in drawn) == 400
    assert all(start < end for start, end, _ in drawn)


def test_each_wider_step_is_the_next_nice_one_at_every_scale() -> None:
    # A step that came back unchanged would widen the bins forever.
    for power in range(-307, 308):
        for digit, wider in [(1, 2), (2, 5), (5, 10)]:
            step = float(f"{digit}e{power}")
            assert _next_nice(step) == float(f"{wider}e{power}")


def test_the_frame_starts_at_the_first_bar_when_the_smallest_value_is_an_edge() -> None:
    gestalt.use_theme()
    # 0.3 / 0.1 is 2.9999999999999996 in floats, which would add an empty bin at 0.2.
    values = pd.DataFrame({"v": [0.3, 0.42, 0.45, 0.51, 0.55, 0.58, 0.61, 0.74] * 2})

    chart = gestalt.histogram(values, x="v")

    (bar,) = [layer for layer in chart.to_dict()["layer"] if layer["mark"]["type"] == "bar"]
    assert bins(chart)[0][:2] == (0.3, 0.4)
    assert bar["encoding"]["x"]["scale"]["domain"][0] == 0.3


def test_missing_values_are_left_out() -> None:
    gestalt.use_theme()
    values = pd.DataFrame({"minutes": [*range(1, 101), None]})

    assert sum(count for _, _, count in bins(gestalt.histogram(values, x="minutes"))) == 100


def test_a_series_draws_small_multiples_on_shared_bins_in_gray_unless_in_focus() -> None:
    gestalt.use_theme()
    trips = TRIPS.assign(minutes=TRIPS["minutes"] + (TRIPS["line"] == "Blue") * 10)

    chart = gestalt.histogram(
        trips, x="minutes", series="line", highlight="Blue", small_multiples=True
    )

    red, blue = chart.to_dict()["vconcat"]
    assert [p["title"]["text"] for p in (red, blue)] == ["Red", "Blue"]
    bar_red, bar_blue = (
        next(layer for layer in p["layer"] if layer["mark"]["type"] == "bar") for p in (red, blue)
    )
    assert bar_red["mark"]["color"] == CONTEXT_GRAY
    assert bar_blue["mark"]["color"] == highlight(False)
    assert bar_red["encoding"]["x"]["scale"] == bar_blue["encoding"]["x"]["scale"]
    assert bar_red["encoding"]["y"]["scale"] == bar_blue["encoding"]["y"]["scale"]
    assert [len(frames(p)) for p in (red, blue)] == [1, 1]
    assert gestalt.check(chart, widths=WIDTHS) == []


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        (
            {"data": TRIPS.assign(minutes=TRIPS["minutes"].astype(str))},
            "histogram() draws 'minutes' as a quantity: its column holds str; convert it to "
            "numbers.",
        ),
        (
            {"series": "line"},
            "histogram() draws a series only as small multiples: series= was given without "
            "small_multiples=True; pass small_multiples=True.",
        ),
        (
            {"highlight": "Red"},
            "histogram() puts a series in Focus: highlight= was given without series=; "
            "pass series=.",
        ),
        (
            {"data": pd.DataFrame({"minutes": [5, 5, 5]})},
            "histogram() shows how values spread: 'minutes' holds one value; pass at least two.",
        ),
        (
            {"data": pd.DataFrame({"minutes": [None, None]}, dtype=float)},
            "histogram() shows how values spread: 'minutes' holds no values; pass at least two.",
        ),
        (
            {"data": pd.DataFrame({"minutes": [1.0, 2.0, float("inf")]})},
            "histogram() counts finite values: 'minutes' holds an infinity; drop it from the data.",
        ),
        (
            {
                "data": TRIPS.assign(line=pd.Categorical(TRIPS["line"], ["Red", "Blue", "Gold"])),
                "series": "line",
                "small_multiples": True,
                "highlight": "Gold",
            },
            "histogram() highlights values of 'line': 'Gold' is not one of them; pick from Red, "
            "Blue.",
        ),
    ],
    ids=[
        "non-numeric",
        "series-alone",
        "highlight-alone",
        "one-value",
        "no-values",
        "infinity",
        "unused-category",
    ],
)
def test_data_a_histogram_cannot_draw_is_refused_with_the_rule_it_breaks(
    kwargs: dict[str, Any], message: str
) -> None:
    gestalt.use_theme()
    arguments: dict[str, Any] = {"data": TRIPS, "x": "minutes"} | kwargs

    with pytest.raises(gestalt.GestaltError, match=re.escape(message)):
        gestalt.histogram(**arguments)
