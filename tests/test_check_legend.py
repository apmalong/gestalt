from typing import Any

import altair as alt
import pandas as pd

import gestalt

# Five regions whose lines end, top to bottom: Central, West, South, North, East.
ENDS = {"East": 10, "North": 30, "South": 50, "West": 70, "Central": 90}
TOP_TO_BOTTOM = ("Central", "West", "South", "North", "East")


def lines(**color: Any) -> alt.Chart:
    rows = [
        {"month": month, "region": region, "sales": value}
        for region, end in ENDS.items()
        for month, value in (("2027-01-01", 50), ("2027-02-01", end))
    ]
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_line()
        .encode(
            x=alt.X("month:T", title=None),
            y=alt.Y("sales:Q", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color("region:N", **color),
        )
        .properties(width=300, height=200)
    )
    return chart


def test_a_legend_out_of_line_end_order_is_a_legend_order_problem() -> None:
    # Altair's legend is alphabetical: Central, East, North, South, West. Four are out of place.
    problems = gestalt.check(lines())

    assert [(p.rule, p.items, p.measured, p.threshold, p.width) for p in problems] == [
        ("legend order", TOP_TO_BOTTOM, 4, 0, None)
    ]


def test_a_legend_sorted_by_line_ends_passes() -> None:
    assert gestalt.check(lines(sort=list(TOP_TO_BOTTOM))) == []


def test_a_horizontal_legend_is_read_left_to_right() -> None:
    chart = lines(sort=list(TOP_TO_BOTTOM), legend=alt.Legend(orient="bottom"))

    assert gestalt.check(chart) == []


def test_a_container_width_chart_reports_legend_order_once() -> None:
    chart = lines().properties(width="container")

    problems = gestalt.check(chart, widths=[390, 1280])

    assert [(p.rule, p.width) for p in problems] == [("legend order", None)]


def test_a_legend_that_names_no_lines_is_not_held_to_line_order() -> None:
    points = lines().mark_point()

    assert gestalt.check(points) == []
