import altair as alt
import pandas as pd

from gestalt import check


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
