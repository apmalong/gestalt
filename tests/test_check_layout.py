from typing import Literal

import altair as alt
import pandas as pd
import pytest

from gestalt import GestaltError, check, lines


def framed(start: str, end: str) -> alt.LayerChart:
    """Points from 1 to 9 along x, with a range frame along x from the ``start`` aggregate of
    the data to the ``end`` one."""
    data = pd.DataFrame({"a": [1, 2, 5, 9], "b": [3, 1, 4, 2]})
    scale = alt.Scale(zero=False, nice=False, padding=8)
    dots = (
        alt.Chart(data)
        .mark_point()
        .encode(x=alt.X("a:Q", scale=scale), y=alt.Y("b:Q", scale=scale))
    )
    frame = (
        alt.Chart(data)
        .mark_rule()
        .encode(x=f"{start}(a):Q", x2=f"{end}(a):Q", y=alt.value("height"))
        .properties(name="gestalt_range_frame_x")
    )
    chart: alt.LayerChart = alt.layer(dots, frame).properties(width=300, height=200)
    return chart


def labels(rows: list[dict[str, object]], width: int | str = 200) -> alt.Chart:
    chart = alt.Chart(pd.DataFrame(rows)).mark_text().encode(x="x:Q", y="y:Q", text="name:N")
    sized: alt.Chart = chart.properties(width=width, height=100)
    return sized


def test_two_labels_drawn_on_top_of_each_other_are_one_overlap_problem() -> None:
    chart = labels([{"x": 1, "y": 1, "name": "East"}, {"x": 1, "y": 1, "name": "North"}])

    problems = check(chart)

    assert [(p.rule, p.items, p.colors, p.threshold) for p in problems] == [
        ("overlap", ("label 'East'", "label 'North'"), (), 0)
    ]
    assert problems[0].measured > 0


def test_a_chart_without_labels_passes() -> None:
    bars = alt.Chart(pd.DataFrame({"x": ["a", "b"], "y": [1, 2]})).mark_bar().encode(x="x", y="y")

    assert check(bars) == []


def test_labels_side_by_side_pass() -> None:
    # 1 and 2 on a 0–2 scale 200px wide put the anchors 100px apart, wider than either label.
    chart = labels([{"x": 1, "y": 1, "name": "East"}, {"x": 2, "y": 1, "name": "North"}])

    assert check(chart) == []


def test_a_container_width_chart_is_measured_at_each_width() -> None:
    # Anchors at 1 and 2 on a 0–2 scale are half the chart's width apart: 30px at a 60px width,
    # where "Central" and "Northeast" cannot both fit, and 300px at 600px.
    rows = [{"x": 1, "y": 1, "name": "Central"}, {"x": 2, "y": 1, "name": "Northeast"}]

    problems = check(labels(rows, width="container"), widths=[60, 600])

    assert [(p.rule, p.width) for p in problems] == [("overlap", 60)]


def test_labels_in_different_panels_are_placed_by_their_panel() -> None:
    # Each panel draws its label at the same spot inside it; the panels sit apart, so they pass.
    rows = [{"x": 1, "y": 1, "name": "East", "p": "a"}, {"x": 1, "y": 1, "name": "North", "p": "b"}]
    chart = labels(rows).facet(column="p:N")

    assert check(chart) == []


def named_lines(
    east_label_at: float, align: str = "left", name_north: bool = True
) -> alt.LayerChart:
    """East rising from y = 10 to 20 and North falling from 70 to 60, over x = 0 to 10, each named
    at its right end.

    The y scale runs 0–100 over 100px and the x scale 0–10 over 200px, so a unit of y is a pixel.
    East's name is drawn at ``east_label_at``; North's at its line, unless ``name_north`` is off.
    """
    rows = [
        {"x": x, "y": y, "name": name, "label_at": east_label_at if name == "East" else end}
        for name, start, end in (("East", 10, 20), ("North", 70, 60))
        for x, y in ((0, start), (10, end))
    ]
    base = alt.Chart(pd.DataFrame(rows)).encode(x=alt.X("x:Q", scale=alt.Scale(domain=[0, 10])))
    y = alt.Y("y:Q", scale=alt.Scale(domain=[0, 100]))
    lines = base.mark_line().encode(y=y, color=alt.Color("name:N", legend=None))
    names = (
        base.transform_filter(
            f"datum.x == 10 && (datum.name == 'East' || {str(name_north).lower()})"
        )
        .mark_text(align=align, dx=4 if align == "left" else -4)
        .encode(y=alt.Y("label_at:Q", scale=alt.Scale(domain=[0, 100])), text="name:N")
    )
    chart: alt.LayerChart = (lines + names).properties(width=200, height=100)
    return chart


def test_labels_beside_their_own_line_ends_pass() -> None:
    assert check(named_lines(east_label_at=20)) == []


def test_a_label_nearer_another_line_than_its_own_is_a_proximity_problem() -> None:
    # East's name sits 12 units under North's line end and 28 over its own.
    problems = check(named_lines(east_label_at=48))

    assert [(p.rule, p.items, p.threshold) for p in problems] == [
        ("label proximity", ("label 'East'", "line 'North'"), 1.5)
    ]
    assert problems[0].measured < 1.5


def test_a_label_drawn_across_another_line_is_an_overlap_problem() -> None:
    # East's name, right-aligned to the line ends at North's height, lies on North's line.
    problems = check(named_lines(east_label_at=60, align="right", name_north=False))

    assert [(p.rule, p.items) for p in problems] == [("overlap", ("label 'East'", "line 'North'"))]
    assert problems[0].measured > 0


def test_a_note_beside_a_line_passes() -> None:
    # A note names no mark, so it is held to overlap only: here it clears North's line.
    lines = named_lines(east_label_at=20, name_north=False)
    note = (
        alt.Chart(pd.DataFrame([{"at": 9, "level": 75, "note": "peak"}]))
        .mark_text()
        .encode(
            x=alt.X("at:Q", scale=alt.Scale(domain=[0, 10])),
            y=alt.Y("level:Q", scale=alt.Scale(domain=[0, 100])),
            text="note:N",
        )
    )

    assert check(lines + note) == []


def test_a_label_on_the_lines_own_y_field_is_paired_by_its_series() -> None:
    # East's name drawn from the same "y" field the lines use, at a value 12 under North's end.
    rows = [{"x": x, "y": y, "name": n} for n, a, b in (("East", 10, 20), ("North", 70, 60))
            for x, y in ((0, a), (10, b))]  # fmt: skip
    rows.append({"x": 10, "y": 48, "name": "East", "label": True})
    data = pd.DataFrame(rows).fillna({"label": False})
    x = alt.X("x:Q", scale=alt.Scale(domain=[0, 10]))
    y = alt.Y("y:Q", scale=alt.Scale(domain=[0, 100]))
    lines = (
        alt.Chart(data)
        .transform_filter("!datum.label")
        .mark_line()
        .encode(x=x, y=y, color=alt.Color("name:N", legend=None))
    )
    name = (
        alt.Chart(data)
        .transform_filter("datum.label")
        .mark_text(align="left", dx=4)
        .encode(x=x, y=y, text="name:N")
    )

    problems = check((lines + name).properties(width=200, height=100))

    assert [(p.rule, p.items) for p in problems] == [
        ("label proximity", ("label 'East'", "line 'North'"))
    ]


def test_a_note_drawn_across_a_line_is_an_overlap_problem() -> None:
    lines = named_lines(east_label_at=20, name_north=False)
    note = (
        alt.Chart(pd.DataFrame([{"at": 9, "level": 62, "note": "peak"}]))
        .mark_text()
        .encode(
            x=alt.X("at:Q", scale=alt.Scale(domain=[0, 10])),
            y=alt.Y("level:Q", scale=alt.Scale(domain=[0, 100])),
            text="note:N",
        )
    )

    problems = check(lines + note)

    assert [(p.rule, p.items) for p in problems] == [("overlap", ("label 'peak'", "line 'North'"))]


def test_a_chart_without_screen_reader_descriptions_is_still_checked() -> None:
    chart = named_lines(east_label_at=48).configure(aria=False)

    assert [p.rule for p in check(chart)] == ["label proximity"]


def points(height: int = 60) -> alt.Chart:
    data = pd.DataFrame({"x": [1, 2, 3, 4], "y": [1, 4, 2, 3], "p": ["a", "a", "b", "b"]})
    chart = alt.Chart(data).mark_point().encode(x="x:Q", y="y:Q")
    sized: alt.Chart = chart.properties(width=100, height=height)
    return sized


def test_facet_panels_with_room_between_them_pass() -> None:
    assert check(points().facet(column="p:N")) == []


def test_facet_panels_with_no_gutter_are_a_gutter_problem() -> None:
    problems = check(points().facet(column="p:N", spacing=0))

    assert [(p.rule, p.items, p.threshold) for p in problems] == [
        ("gutter", ("panel 1", "panel 2"), 1.5)
    ]
    assert problems[0].measured < 1.5


def test_side_by_side_panels_of_different_heights_line_up_at_the_top() -> None:
    # Vega-Lite lines up the tops; the bottoms end 20px apart, which panels side by side may.
    assert check(alt.hconcat(points(height=60), points(height=80))) == []


def test_side_by_side_panels_whose_tops_differ_are_misaligned() -> None:
    # Centred on the 80px panel, the 60px one starts (80 - 60) / 2 = 10px lower.
    problems = check(alt.hconcat(points(height=60), points(height=80), center=True))

    assert [(p.rule, p.measured, p.threshold) for p in problems] == [("panel alignment", 10, 1)]


def test_a_wrapped_facet_with_an_empty_slot_passes() -> None:
    # Five panels in three columns: the third column's x axis hangs under an empty slot,
    # off the corner of panel 5, and is no gap inside it.
    data = pd.DataFrame({"x": range(10), "y": range(10), "p": [f"p{i % 5}" for i in range(10)]})
    panel = alt.Chart(data).mark_point().encode(x="x:Q", y="y:Q").properties(width=100, height=70)

    assert check(panel.facet(facet="p:N", columns=3)) == []


def test_facets_stacked_in_a_concatenation_pass() -> None:
    # The concatenation's own groups only hold the facets; their cells are the Panels.
    assert check(alt.vconcat(points().facet(column="p:N"), points().facet(column="p:N"))) == []


def test_panels_nested_in_concatenations_are_all_checked() -> None:
    # Two stacks side by side, one starting with a 60px panel and the other with a 40px one:
    # their second panels start 60 - 40 = 20px apart. In reading order the right stack's second
    # panel, starting higher, is panel 3 and the left one's panel 4.
    left = alt.vconcat(points(height=60), points(height=60))
    right = alt.vconcat(points(height=40), points(height=60))

    chart = alt.hconcat(left, right, spacing=40)  # room enough between the stacks to group

    assert [(p.rule, p.items, p.measured) for p in check(chart)] == [
        ("panel alignment", ("panel 4", "panel 3"), 20)
    ]


def test_stacks_no_farther_apart_than_their_own_parts_are_a_section_gap_problem() -> None:
    # Two stacks of two panels, 20px between panels and 20px between the stacks: the stacks
    # do not read as two groups.
    stack = alt.vconcat(points(), points(), spacing=20)
    problems = check(alt.vconcat(stack, stack, spacing=20))

    assert [(p.rule, p.items, p.threshold, p.width) for p in problems] == [
        ("section gap", ("view 1", "view 2"), 1.5, None)
    ]
    assert problems[0].measured == pytest.approx(1, abs=0.05)


def test_stacks_twice_as_far_apart_as_their_own_parts_pass() -> None:
    stack = alt.vconcat(points(), points(), spacing=20)

    assert check(alt.vconcat(stack, stack, spacing=40)) == []


def test_stacks_side_by_side_no_farther_apart_than_their_own_parts_are_a_section_gap_problem() -> (
    None
):
    stack = alt.vconcat(points(), points(), spacing=20)

    problems = check(alt.hconcat(stack, stack, spacing=20))

    assert [(p.rule, p.items) for p in problems] == [("section gap", ("view 1", "view 2"))]


def test_a_section_gap_problem_names_the_views_by_where_they_sit() -> None:
    # The second stack, inside the first part, holds stacks 20px apart whose panels are too.
    stack = alt.vconcat(points(), points(), spacing=20)
    inner = alt.vconcat(stack, stack, spacing=20)

    problems = check(alt.vconcat(points(), inner, spacing=80))

    assert [(p.rule, p.items) for p in problems] == [("section gap", ("view 2.1", "view 2.2"))]


def regions(colors: list[str]) -> alt.Chart:
    """Two points, North and South, colored by region in ``colors``."""
    data = pd.DataFrame({"x": [1, 2], "y": [1, 2], "region": ["North", "South"]})
    scale = alt.Scale(domain=["North", "South"], range=colors)
    chart = (
        alt.Chart(data)
        .mark_point(filled=True)
        .encode(x="x:Q", y="y:Q", color=alt.Color("region:N", scale=scale))
    )
    sized: alt.Chart = chart.properties(width=100, height=60)
    return sized


def test_a_value_drawn_in_two_colors_is_a_one_color_per_value_problem() -> None:
    # Each part keeps its own colors: North blue, then vermillion; South green, then blue.
    chart = alt.vconcat(
        regions(["#0072B2", "#009E73"]), regions(["#D55E00", "#0072B2"]), spacing=40
    ).resolve_scale(color="independent")

    problems = check(chart)

    assert [(p.rule, p.items, p.colors, p.measured, p.threshold, p.width) for p in problems] == [
        ("one color per value", ("region 'North'",), ("#0072B2", "#D55E00"), 2, 1, None),
        ("one color per value", ("region 'South'",), ("#0072B2", "#009E73"), 2, 1, None),
    ]


def test_parts_sharing_one_color_scale_draw_one_color_per_value() -> None:
    # Vega-Lite shares a stack's color scale by default, and draws the first part's colors in
    # both: what counts is what is drawn.
    chart = alt.vconcat(regions(["#0072B2", "#009E73"]), regions(["#D55E00", "#0072B2"]))

    assert [p.rule for p in check(chart) if p.rule == "one color per value"] == []


def test_gray_and_a_color_for_one_value_pass() -> None:
    # Context gray stays gray: a value in gray beside the same value in color is not two colors.
    chart = alt.vconcat(
        regions(["#0072B2", "#009E73"]), regions(["#8c8c8c", "#009E73"]), spacing=40
    ).resolve_scale(color="independent")

    assert [p.rule for p in check(chart) if p.rule == "one color per value"] == []


def test_a_legend_is_held_to_the_order_of_the_lines_in_its_own_view_only() -> None:
    # North's line ends above South's; the dots below list South first, with no lines of their
    # own to follow.
    ends = pd.DataFrame(
        {"x": [1, 2, 1, 2], "y": [1, 9, 1, 2], "region": ["North"] * 2 + ["South"] * 2}
    )
    trend = (
        alt.Chart(ends)
        .mark_line()
        .encode(x="x:Q", y="y:Q", color=alt.Color("region:N", legend=None))
    )
    legend = alt.Legend(orient="top", values=["South", "North"])
    dots = (
        alt.Chart(ends)
        .mark_point()
        .encode(x="x:Q", y="y:Q", color=alt.Color("region:N", legend=legend))
    )
    chart = alt.vconcat(
        trend.properties(width=200, height=100), dots.properties(width=200, height=100), spacing=40
    ).resolve_scale(color="independent")

    assert [p.rule for p in check(chart) if p.rule == "legend order"] == []


def sales(values: list[int], mark: Literal["line", "point"] = "line") -> alt.Chart:
    """Sales over two months, drawn with ``mark``."""
    data = pd.DataFrame({"month": pd.to_datetime(["2026-01-01", "2026-02-01"]), "sales": values})
    chart = alt.Chart(data, mark=mark).encode(x="month:T", y="sales:Q")
    sized: alt.Chart = chart.properties(width=100, height=60)
    return sized


def test_one_chart_twice_on_different_ranges_is_a_shared_ranges_problem() -> None:
    chart = alt.vconcat(sales([1, 5]), sales([10, 50]), spacing=40)

    problems = [p for p in check(chart) if p.rule == "shared ranges"]

    assert [(p.items, p.measured, p.threshold, p.width) for p in problems] == [
        (("y", "view 1", "view 2"), 2, 1, None)
    ]


def test_one_chart_twice_on_the_same_ranges_passes() -> None:
    chart = alt.vconcat(sales([1, 5]), sales([2, 5]), spacing=40)

    assert [p for p in check(chart) if p.rule == "shared ranges"] == []


def test_different_charts_on_the_same_fields_keep_their_own_ranges() -> None:
    chart = alt.vconcat(sales([1, 5]), sales([10, 50], mark="point"), spacing=40)

    assert [p for p in check(chart) if p.rule == "shared ranges"] == []


def test_views_resolved_as_independent_keep_their_own_ranges() -> None:
    chart = alt.vconcat(sales([1, 5]), sales([10, 50]), spacing=40).resolve_scale(y="independent")

    assert [p for p in check(chart) if p.rule == "shared ranges"] == []


def test_row_names_farther_from_their_panel_than_the_gutter_are_a_gutter_problem() -> None:
    # With no y axis, each row's name is its nearest label: 20px from its panel, while the rows
    # sit only 20px apart.
    data = pd.DataFrame({"x": [1, 2, 3, 4], "y": [1, 4, 2, 3], "p": ["a", "a", "b", "b"]})
    panel = alt.Chart(data).mark_point().encode(x="x:Q", y=alt.Y("y:Q", axis=None))
    row = alt.Row("p:N", header=alt.Header(labelPadding=20, labelAngle=0))
    problems = check(panel.properties(width=100, height=60).facet(row=row, spacing=20))

    assert [(p.rule, p.items) for p in problems] == [("gutter", ("panel 1", "panel 2"))]


def test_facet_panels_on_independent_scales_are_a_shared_scales_problem() -> None:
    chart = points().facet(column="p:N").resolve_scale(y="independent")

    assert [(p.rule, p.items, p.width) for p in check(chart)] == [("shared scales", ("y",), None)]


def test_facet_panels_shorter_than_a_line_of_text_are_a_panel_height_problem() -> None:
    problems = check(points(height=20).facet(column="p:N"))

    assert [(p.rule, p.items, p.measured, p.threshold) for p in problems] == [
        ("panel height", ("panel 1",), 20, 24),
        ("panel height", ("panel 2",), 20, 24),
    ]


def test_small_multiples_of_lines_pass_the_panel_rules() -> None:
    data = pd.DataFrame({"t": [1, 2, 3] * 3, "v": [1, 3, 2, 4, 5, 6, 2, 2, 3], "s": [*"aaabbbccc"]})
    chart = lines(data, "t", "v", series="s", small_multiples=True)

    rules = {p.rule for p in check(chart, widths=(390, 1280))}
    assert not rules & {"shared scales", "panel height"}


def test_a_range_frame_spanning_the_data_passes() -> None:
    assert check(framed("min", "max")) == []


def test_a_range_frame_stopping_short_of_the_data_is_a_range_frame_problem() -> None:
    # The frame ends at the median, 3.5, not at the largest value, 9: 0.69 of the way back.
    problems = check(framed("min", "median"))

    assert [(p.rule, p.items, p.threshold) for p in problems] == [("range frame", ("x frame",), 1)]
    assert problems[0].measured > 100


def test_a_range_frame_running_past_the_data_is_a_range_frame_problem() -> None:
    # The frame runs to the sum, 17, far past the largest value, 9.
    problems = check(framed("min", "sum"))

    assert [(p.rule, p.items) for p in problems] == [("range frame", ("x frame",))]


def bars_filling(container: dict[str, object] | None = None) -> alt.Chart:
    """Bars named down y whose width comes from the container."""
    data = pd.DataFrame({"name": ["North", "South"], "value": [3, 5]})
    chart = alt.Chart(data).mark_bar().encode(x="value:Q", y="name:N")
    sized: alt.Chart = chart.properties(width="container", **(container or {}))
    return sized


def test_a_stack_whose_plots_take_the_whole_container_does_not_fit_it() -> None:
    stacked = alt.vconcat(bars_filling(), bars_filling())

    problems = [p for p in check(stacked, widths=[390, 1280]) if p.rule == "fits its container"]

    assert [(p.items, p.threshold, p.width) for p in problems] == [
        (("chart",), 390, 390),
        (("chart",), 1280, 1280),
    ]
    assert all(p.measured > p.threshold for p in problems)


def test_a_stack_fitted_to_its_container_fits_it() -> None:
    stacked = alt.vconcat(bars_filling(), bars_filling()).properties(
        autosize=alt.AutoSizeParams(type="fit-x", contains="padding")
    )

    assert check(stacked, widths=[390, 1280]) == []


def test_check_refuses_a_background_it_cannot_read() -> None:
    chart = alt.Chart(pd.DataFrame({"n": ["East"]}))
    text = chart.mark_text().encode(text="n:N").properties(background="notacolor")

    with pytest.raises(GestaltError, match="cannot read the color 'notacolor'"):
        check(text)
