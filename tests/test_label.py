from collections.abc import Iterator
from typing import Any

import altair as alt
import pandas as pd
import pytest

import gestalt

# Five regions whose lines end 20 units apart on a 0–100 scale 200px tall: 40px between names.
ENDS = {"East": 10, "North": 30, "South": 50, "West": 70, "Central": 90}


def sales() -> pd.DataFrame:
    rows = [
        {"month": month, "region": region, "sales": 50 + (end - 50) * step / 5, "store": store}
        for region, end in ENDS.items()
        for step, month in enumerate(pd.date_range("2027-01-01", periods=6, freq="MS"))
        for store in ("a", "b")
    ]
    return pd.DataFrame(rows)


def lines(**encoding: Any) -> alt.Chart:
    chart: alt.Chart = (
        alt.Chart(sales())
        .mark_line()
        .encode(
            x=alt.X("month:T", title=None),
            y=alt.Y("mean(sales):Q", scale=alt.Scale(domain=[0, 100])),
            **({"color": "region:N"} | encoding),
        )
        .properties(width=300, height=200)
    )
    return chart


@pytest.fixture(params=[False, True], ids=["light", "dark"])
def dark(request: pytest.FixtureRequest) -> Iterator[bool]:
    gestalt.use_theme(dark=request.param)
    yield request.param
    gestalt.use_theme()


def test_label_names_each_series_in_place_of_its_legend() -> None:
    spec = gestalt.label(lines()).to_dict()

    drawn, names = spec["layer"]
    assert drawn["encoding"]["color"]["legend"] is None
    assert names["mark"]["type"] == "text"
    assert names["encoding"]["text"]["field"] == "region"


def test_the_series_field_is_found_on_detail_when_the_chart_has_no_color() -> None:
    chart = lines(color=alt.value("gray"), detail="region:N")

    names = gestalt.label(chart).to_dict()["layer"][1]

    assert names["encoding"]["text"]["field"] == "region"


def test_two_fields_on_detail_and_no_color_ask_for_the_field() -> None:
    chart = lines(color=alt.value("gray"), detail=["region:N", "store:N"])

    with pytest.raises(ValueError, match="region, store"):
        gestalt.label(chart)
    assert gestalt.label(chart, "store").to_dict()["layer"][1]["encoding"]["text"]["field"] == (
        "store"
    )


def test_a_field_the_lines_are_not_split_by_is_refused() -> None:
    with pytest.raises(ValueError, match="month"):
        gestalt.label(lines(), "month")


def test_a_legend_for_another_field_stays() -> None:
    chart = lines(color="region:N", strokeDash="store:N")

    drawn = gestalt.label(chart).to_dict()["layer"][0]

    assert "legend" not in drawn["encoding"]["strokeDash"]


@pytest.mark.parametrize(
    "composed",
    [
        lambda: lines() + alt.Chart(sales()).mark_rule().encode(y="mean(sales):Q"),
        lambda: lines().facet(column="store:N"),
        lambda: lines().encode(column="store:N"),
        lambda: alt.hconcat(lines(), lines()),
    ],
    ids=["layer of lines and a rule", "facet", "facet encoding", "concat"],
)
def test_a_composed_chart_is_refused_with_the_order_to_compose_in(composed: Any) -> None:
    with pytest.raises(ValueError, match="label the line chart first, then"):
        gestalt.label(composed())


@pytest.mark.parametrize(
    "chart",
    [
        lambda: lines().mark_area(),
        lambda: lines().mark_point(),
        lambda: lines().encode(order="sales:Q"),
    ],
    ids=["area", "point", "order"],
)
def test_a_chart_that_is_not_lines_ending_at_the_right_is_refused(chart: Any) -> None:
    with pytest.raises(ValueError, match="names lines at their right end"):
        gestalt.label(chart())


def test_end_labels_pass_the_layout_check(dark: bool) -> None:
    assert gestalt.check(gestalt.label(lines())) == []


def test_labelling_then_faceting_names_the_lines_in_every_panel() -> None:
    faceted = gestalt.label(lines()).facet(column="store:N")

    assert gestalt.check(faceted) == []


def test_a_label_too_light_to_read_is_a_label_contrast_problem() -> None:
    gestalt.use_theme()
    note = alt.Chart(pd.DataFrame([{"x": 1, "y": 1, "name": "East"}]))
    chart = note.mark_text(color="#bbbbbb").encode(x="x:Q", y="y:Q", text="name:N")

    problems = gestalt.check(chart)

    assert [(p.rule, p.items, p.threshold) for p in problems] == [
        ("label contrast", ("label 'East'",), 4.5)
    ]
    assert problems[0].measured < 4.5


def crossing(x: alt.X, at: list[Any]) -> alt.Chart:
    """Two series that meet at y = 50 at the first two x values and end 80 units apart: a name
    placed anywhere but the drawn right end covers the other line's name."""
    rows = [
        {"x": x_value, "y": y, "region": region}
        for region, ys in (("East", (50, 50, 10)), ("North", (50, 50, 90)))
        for x_value, y in zip(at, ys, strict=True)
    ]
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_line()
        .encode(x=x, y=alt.Y("y:Q", scale=alt.Scale(domain=[0, 100])), color="region:N")
        .properties(width=200, height=200)
    )
    return chart


def test_names_follow_the_x_order_the_chart_sorts_by() -> None:
    # Alphabetically "mid" comes last; the chart draws "high" at its right end.
    chart = crossing(alt.X("x:O", sort=["low", "mid", "high"]), ["low", "mid", "high"])

    assert gestalt.check(gestalt.label(chart)) == []


def test_names_follow_a_reversed_x_scale() -> None:
    # The largest x is drawn at the left, where the lines meet.
    chart = crossing(alt.X("x:Q", scale=alt.Scale(reverse=True)), [2, 1, 0])

    assert gestalt.check(gestalt.label(chart)) == []


def test_an_x_sorted_by_another_field_is_refused() -> None:
    chart = crossing(alt.X("x:O", sort="-y"), ["low", "mid", "high"])

    with pytest.raises(ValueError, match="names lines at their right end"):
        gestalt.label(chart)


def test_lines_colored_by_a_selection_are_refused() -> None:
    pick = alt.selection_point(fields=["region"])
    chart = (
        lines().add_params(pick).encode(color=alt.condition(pick, "region:N", alt.value("gray")))
    )

    with pytest.raises(ValueError, match="colors must be fixed"):
        gestalt.label(chart)


def test_a_chart_on_its_own_background_is_labelled_against_it(dark: bool) -> None:
    chart = lines().properties(background="#202020")

    labelled = gestalt.label(chart)

    assert labelled.to_dict()["background"] == "#202020"
    assert [p.rule for p in gestalt.check(labelled)] == []


def ending_at(ends: dict[str, float], height: int = 200) -> alt.Chart:
    """One line per series, rising from 50 to its end value over two months, on a 0–100 scale."""
    rows = [
        {"month": month, "region": region, "sales": value}
        for region, end in ends.items()
        for month, value in (("2027-01-01", 50), ("2027-02-01", end))
    ]
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_line()
        .encode(
            x=alt.X("month:T", title=None),
            y=alt.Y("sales:Q", scale=alt.Scale(domain=[0, 100])),
            color="region:N",
        )
        .properties(width="container", height=height)
    )
    return chart


def test_names_of_lines_ending_close_together_move_apart(dark: bool) -> None:
    # East and North end 4 units (8px) apart, as in the gallery: their names would cover each other.
    chart = ending_at({"East": 55, "North": 59, "South": 20, "West": 85})

    assert gestalt.check(gestalt.label(chart), widths=[390, 1280]) == []


def test_names_too_many_for_the_height_are_still_reported() -> None:
    # Eight names cannot fit in 40px: label() places them as well as it can, check() says so.
    chart = ending_at({f"Region {i}": 40 + i for i in range(8)}, height=40)

    problems = gestalt.check(gestalt.label(chart))

    assert "overlap" in {p.rule for p in problems}


def end_label_colors(labelled: alt.LayerChart) -> dict[str, str]:
    """Each series' name color, from the scales of the chart's text layers."""
    colors: dict[str, str] = {}
    for layer in labelled.to_dict()["layer"]:
        if layer["mark"]["type"] == "text":
            scale = layer["encoding"]["color"]["scale"]
            colors |= dict(zip(scale["domain"], scale["range"], strict=True))
    return colors


def test_a_focus_chart_is_named_in_the_colors_of_its_lines(dark: bool) -> None:
    labelled = gestalt.label(gestalt.focus(lines(), "region", "East"))

    assert gestalt.check(labelled) == []
    colors = end_label_colors(labelled)
    assert set(colors) == set(ENDS)
    assert len({colors[r] for r in ENDS if r != "East"} | {colors["East"]}) == 2


def test_a_focus_chart_keeps_no_legend_for_its_names() -> None:
    labelled = gestalt.label(gestalt.focus(lines(), "region", ["East", "West"])).to_dict()

    assert [layer["encoding"]["color"].get("legend", "none") for layer in labelled["layer"]] == [
        "none",  # the gray context is a constant color: it never had a legend
        None,
        None,
        None,
    ]


def test_a_hover_focus_chart_is_refused() -> None:
    with pytest.raises(ValueError, match="colors must be fixed"):
        gestalt.label(gestalt.focus(lines(), "region", on="hover"))


def test_a_line_chart_that_pans_and_zooms_is_labelled() -> None:
    # Its selection moves the scales, not the colors.
    assert gestalt.check(gestalt.label(lines().interactive())) == []


def test_a_series_drawn_in_two_layers_is_named_once() -> None:
    assert gestalt.check(gestalt.label(lines() + lines())) == []
