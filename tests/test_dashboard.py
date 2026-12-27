"""Dashboards: Forms gestalt arranges into one Spec, in the order of importance given (ADR 0013)."""

import json
from collections.abc import Callable
from typing import Any

import altair as alt
import pandas as pd
import pytest

import gestalt
from gestalt import layout
from gestalt.palettes import CONTEXT_GRAY
from gestalt.theme import TopLevel

SALES = pd.DataFrame(
    {
        "month": pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"] * 2),
        "region": ["North"] * 3 + ["South"] * 3,
        "Sales index": [100, 104, 109, 100, 97, 95],
    }
)
LAST_MONTH = pd.DataFrame({"region": ["North", "South"], "Sales index": [109, 95]})
KPIS = pd.DataFrame(
    {"kpi": ["Revenue", "Margin"], "actual": [80, 40], "goal": [90, 45]}
    | {"poor": [50, 20], "fair": [75, 35], "good": [100, 50]}
)

EVERY_FORM: dict[str, Callable[[], TopLevel]] = {
    "lines": lambda: gestalt.lines(SALES, x="month", y="Sales index", series="region"),
    "bars": lambda: gestalt.bars(LAST_MONTH, x="Sales index", y="region"),
    "dots": lambda: gestalt.dots(LAST_MONTH, x="Sales index", y="region"),
    "scatter": lambda: gestalt.scatter(SALES, x="Sales index", y="Sales index"),
    "slope": lambda: gestalt.slope(
        SALES[SALES.month.dt.month < 3], x="month", y="Sales index", series="region"
    ),
    "histogram": lambda: gestalt.histogram(SALES, x="Sales index"),
    "bullet": lambda: gestalt.bullet(
        KPIS, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"]
    ),
}
"""A chart from each Form, drawn from the tables above."""


def test_forms_stack_into_one_spec_in_the_order_given() -> None:
    trend = gestalt.lines(SALES, x="month", y="Sales index", series="region")
    latest = gestalt.bars(LAST_MONTH, x="Sales index", y="region")

    spec = gestalt.dashboard(trend, latest).to_dict()

    rows = spec["vconcat"]
    assert ["month" in json.dumps(row) for row in rows] == [True, False]  # lines, then bars
    assert "config" in spec
    assert all("config" not in row for row in rows)
    assert gestalt.check(gestalt.dashboard(trend, latest), widths=[390, 1280]) == []


def test_the_title_heads_the_whole_a_step_up_the_typographic_scale() -> None:
    trend = gestalt.lines(SALES, x="month", y="Sales index", series="region", title="Trend")

    spec = gestalt.dashboard(trend, title="Sales").to_dict()

    assert (spec["title"]["text"], spec["title"]["fontSize"]) == ("Sales", 21)
    assert spec["vconcat"][0]["title"]["text"] == "Trend"  # a part keeps its Form's own title


def test_no_parts_is_refused() -> None:
    with pytest.raises(
        gestalt.GestaltError,
        match=r"^dashboard\(\) arranges Forms: it was given none; pass at least one Form\.$",
    ):
        gestalt.dashboard()


def test_a_chart_no_form_drew_is_refused() -> None:
    trend = gestalt.lines(SALES, x="month", y="Sales index", series="region")
    by_hand = alt.Chart(LAST_MONTH).mark_bar().encode(x="Sales index", y="region")

    with pytest.raises(
        gestalt.GestaltError,
        match=r"^dashboard\(\) arranges Forms: part 2 is not a chart a Form or dashboard\(\) drew; "
        r"draw it with a Form\.$",
    ):
        gestalt.dashboard(trend, by_hand)


def test_a_dashboard_passed_as_a_part_is_a_section() -> None:
    trend = EVERY_FORM["lines"]()
    regions = gestalt.dashboard(EVERY_FORM["bars"](), EVERY_FORM["bullet"](), title="Regions")

    whole = gestalt.dashboard(trend, regions, title="Sales")

    spec = whole.to_dict()
    section = spec["vconcat"][1]
    assert (section["title"]["text"], section["title"]["fontSize"]) == ("Regions", 18)  # 21, 18
    assert len(section["vconcat"]) == 2
    assert all(key not in section for key in ("config", "usermeta", "autosize"))
    assert (spec["spacing"], section["spacing"]) == (64, 32)  # Sections a step further apart
    assert gestalt.check(whole, widths=[390, 1280]) == []


def test_a_section_titled_with_altair_steps_its_title_down_and_keeps_the_rest() -> None:
    plain = gestalt.dashboard(EVERY_FORM["bars"]()).properties(title="Regions")
    subtitled = gestalt.dashboard(EVERY_FORM["dots"]()).properties(
        title=alt.Title("Goals", subtitle="This quarter")
    )

    rows = gestalt.dashboard(plain, subtitled).to_dict()["vconcat"]

    assert [(row["title"]["text"], row["title"]["fontSize"]) for row in rows] == [
        ("Regions", 18),
        ("Goals", 18),
    ]
    assert rows[1]["title"]["subtitle"] == "This quarter"


def test_a_section_inside_a_section_is_refused() -> None:
    inner = gestalt.dashboard(EVERY_FORM["bars"]())
    middle = gestalt.dashboard(EVERY_FORM["lines"](), inner)

    with pytest.raises(
        gestalt.GestaltError,
        match=r"^dashboard\(\) nests Sections one level deep: part 2 holds a Section of its own; "
        r"pass that Section's parts here instead\.$",
    ):
        gestalt.dashboard(EVERY_FORM["dots"](), middle)


def test_a_form_changed_with_altair_is_still_a_form() -> None:
    trend = gestalt.lines(SALES, x="month", y="Sales index", series="region")

    taller = trend.properties(height=200)

    assert gestalt.dashboard(taller).to_dict()["vconcat"][0]["height"] == 200


@pytest.mark.parametrize("form", sorted(EVERY_FORM))
def test_every_form_draws_a_part(form: str) -> None:
    part = EVERY_FORM[form]()

    assert "vconcat" in gestalt.dashboard(part).to_dict()


def test_parts_drawn_for_different_backgrounds_are_refused() -> None:
    light = EVERY_FORM["bars"]()
    gestalt.use_theme(dark=True)
    dark = EVERY_FORM["dots"]()

    with pytest.raises(
        gestalt.GestaltError,
        match=r"^dashboard\(\) draws for one background: part 1 was drawn for light and part 2 "
        r"for dark; draw every part after the same use_theme\(\)\.$",
    ):
        gestalt.dashboard(light, dark)


def test_a_dashboard_of_dark_parts_is_dark() -> None:
    gestalt.use_theme(dark=True)

    spec = gestalt.dashboard(EVERY_FORM["bars"](), EVERY_FORM["dots"]()).to_dict()

    assert spec["config"]["background"] == gestalt.theme_config(dark=True)["config"]["background"]


def test_stacked_parts_line_up_whatever_their_form() -> None:
    parts = [EVERY_FORM[form]() for form in ("lines", "bars", "bullet")]

    assert gestalt.check(gestalt.dashboard(*parts), widths=[390, 1280]) == []


def sectioned() -> TopLevel:
    """A titled Dashboard of two Sections: the y axis title of the lines and the bullet's longest
    name reach furthest left, by different amounts."""
    long_names = KPIS.assign(kpi=["Revenue", "New customers this quarter"])
    regions = gestalt.dashboard(
        gestalt.lines(SALES, x="month", y="Sales index", series="region", title="Trend"),
        gestalt.bars(LAST_MONTH, x="Sales index", y="region", title="Last month"),
        title="Regions",
    )
    goals = gestalt.dashboard(
        gestalt.bullet(
            long_names, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"]
        ),
        title="Goals",
    )
    return gestalt.dashboard(regions, goals, title="Sales")


def flat() -> TopLevel:
    """An untitled Dashboard of two parts, the second titled with Altair to sit in the middle."""
    middle = alt.Title("Last month", anchor="middle")
    return gestalt.dashboard(
        gestalt.lines(SALES, x="month", y="Sales index", series="region", title="Trend"),
        gestalt.bars(LAST_MONTH, x="Sales index", y="region").properties(title=middle),
    )


@pytest.mark.parametrize("width", [390, 1280])
@pytest.mark.parametrize(
    ("build", "count"), [(sectioned, 5), (flat, 2)], ids=["with sections", "without"]
)
def test_every_title_starts_on_the_dashboards_left_edge(
    build: Callable[[], TopLevel], count: int, width: int
) -> None:
    root = layout.scene(layout.fitted(build().to_dict(), width))
    pieces = layout.furniture(root)

    drawn = [p.box for p in pieces if p.role != "title-text"] + [p.box for p in layout.panels(root)]
    edge = min(box.x1 for box in drawn)
    starts = [piece.box.x1 for piece in pieces if piece.role == "title-text"]

    assert len(starts) == count
    assert all(abs(start - edge) <= 1 for start in starts), (edge, starts)


TREND = pd.DataFrame(
    {
        "month": pd.to_datetime(["2026-01-01", "2026-02-01"] * 3),
        "region": ["North"] * 2 + ["West"] * 2 + ["South"] * 2,
        "Sales index": [100, 109, 100, 103, 100, 95],
    }
)
"""Three regions whose lines end North, West, South from the top, so ``lines`` colors them
blue, vermillion and green, in that order."""
QUARTERS = pd.DataFrame(
    {
        "quarter": ["Q1", "Q2"] * 3,
        "region": ["South"] * 2 + ["West"] * 2 + ["North"] * 2,
        "Sales index": [90, 92, 110, 111, 120, 118],
    }
)
"""The same regions, which ``dots`` alone colors left to right along its first row: South,
furthest left, first."""


def colors_of(chart: TopLevel) -> dict[str, set[str]]:
    """Every color each region is drawn in, text aside."""
    spec = chart.to_dict()
    root = layout.scene(layout.fitted(spec, 600))
    found: dict[str, set[str]] = {}
    for drawn in layout.value_colors(spec, root):
        found.setdefault(drawn.value, set()).add(drawn.color)
    return found


def test_a_value_keeps_the_color_the_first_part_gave_it() -> None:
    trend = gestalt.lines(TREND, x="month", y="Sales index", series="region")
    quarters = gestalt.dots(QUARTERS, x="Sales index", y="quarter", series="region")
    assert colors_of(quarters)["South"] != colors_of(trend)["South"]  # alone, they disagree

    whole = gestalt.dashboard(trend, quarters)

    assert colors_of(whole) == colors_of(trend)
    assert gestalt.check(whole, widths=[390, 1280]) == []


def test_a_highlight_takes_the_color_an_earlier_part_gave_its_value() -> None:
    trend = gestalt.lines(TREND, x="month", y="Sales index", series="region")
    latest = TREND[TREND.month == TREND.month.max()]
    south = gestalt.bars(latest, x="Sales index", y="region", highlight="South")
    assert colors_of(south)["South"] == {"#0072B2"}  # alone, the Highlight

    whole = gestalt.dashboard(trend, south)

    assert colors_of(whole)["South"] == colors_of(trend)["South"]


def test_a_value_highlighted_first_keeps_the_highlight_and_others_take_other_colors() -> None:
    latest = TREND[TREND.month == TREND.month.max()]
    south = gestalt.bars(latest, x="Sales index", y="region", highlight="South")
    trend = gestalt.lines(TREND, x="month", y="Sales index", series="region")

    drawn = colors_of(gestalt.dashboard(south, trend))

    colored = {value: colors - {CONTEXT_GRAY} for value, colors in drawn.items()}
    assert colored["South"] == colors_of(south)["South"]  # the Highlight
    assert all(len(colors) == 1 for colors in colored.values())
    assert len({next(iter(colors)) for colors in colored.values()}) == 3  # each its own


def test_a_highlight_of_several_values_stays_one_color() -> None:
    latest = TREND[TREND.month == TREND.month.max()]
    both = gestalt.bars(latest, x="Sales index", y="region", highlight=["North", "South"])

    drawn = colors_of(gestalt.dashboard(both))

    assert drawn["North"] == drawn["South"] == {"#0072B2"}


def test_values_highlighted_in_one_color_and_told_apart_later_are_refused() -> None:
    latest = TREND[TREND.month == TREND.month.max()]
    both = gestalt.bars(latest, x="Sales index", y="region", highlight=["North", "South"])
    trend = gestalt.lines(TREND, x="month", y="Sales index", series="region")

    with pytest.raises(
        gestalt.GestaltError,
        match=r"^dashboard\(\) gives each value one color: 'region' values 'North' and 'South' "
        r"share a color in one part and are told apart in a later one; put the part that "
        r"tells them apart first\.$",
    ):
        gestalt.dashboard(both, trend)


def test_more_colored_values_of_a_field_than_the_palette_holds_are_refused() -> None:
    first = TREND.assign(region=TREND.region.map({"North": "A", "West": "B", "South": "C"}))
    second = QUARTERS.assign(region=QUARTERS.region.map({"South": "D", "West": "E", "North": "F"}))

    with pytest.raises(
        gestalt.GestaltError,
        match=r"^dashboard\(\) gives each value one color: 'region' has more colored values "
        r"across its parts than the 5 colors of the light palette; color fewer values\.$",
    ):
        gestalt.dashboard(
            gestalt.lines(first, x="month", y="Sales index", series="region"),
            gestalt.dots(second, x="Sales index", y="quarter", series="region"),
        )


def test_a_background_changed_with_altair_is_named_by_its_color() -> None:
    light = EVERY_FORM["bars"]()
    red = EVERY_FORM["dots"]().configure(background="#ff0000")

    with pytest.raises(
        gestalt.GestaltError,
        match=r"^dashboard\(\) draws for one background: part 1 was drawn for light and part 2 "
        r"for #ff0000; draw every part after the same use_theme\(\)\.$",
    ):
        gestalt.dashboard(light, red)


def bare(chart: TopLevel) -> TopLevel:
    """``chart`` without what only a whole chart holds, so Altair can stack it by hand."""
    copy = chart.copy()
    copy.autosize = copy.config = copy.usermeta = alt.Undefined
    return copy


def ranges_of(chart: TopLevel) -> dict[tuple[str, str], tuple[float, float]]:
    """The range each view of a Dashboard draws x and y over, held to one range or not."""
    spec = layout.fitted(chart.to_dict(), 600)
    return {
        (ranged.view, ranged.channel): ranged.domain
        for group in layout.shared_ranges(spec)
        for ranged in group
    }


def test_parts_of_the_same_form_on_the_same_fields_share_their_ranges() -> None:
    lower = gestalt.lines(SALES, x="month", y="Sales index", series="region")
    higher = gestalt.lines(
        SALES.assign(**{"Sales index": SALES["Sales index"] * 2}),
        x="month",
        y="Sales index",
        series="region",
    )
    apart = ranges_of(alt.vconcat(bare(lower), bare(higher)))
    assert apart[("view 1", "y")] != apart[("view 2", "y")]  # alone, each its own

    whole = gestalt.dashboard(lower, higher)

    drawn = ranges_of(whole)
    assert drawn[("view 1", "y")] == drawn[("view 2", "y")]
    assert drawn[("view 1", "y")][0] <= 95 and drawn[("view 1", "y")][1] >= 218
    assert gestalt.check(whole, widths=[390, 1280]) == []


@pytest.mark.parametrize("form", EVERY_FORM)
def test_a_dashboard_takes_two_charts_of_any_form_on_the_same_fields(form: str) -> None:
    drawn = gestalt.dashboard(EVERY_FORM[form](), EVERY_FORM[form]())

    assert gestalt.check(drawn, widths=[390, 1280]) == []


def times(table: pd.DataFrame, scale: float) -> pd.DataFrame:
    """``table`` with its sales index multiplied by ``scale``."""
    return table.assign(**{"Sales index": table["Sales index"] * scale})


BARS: dict[str, tuple[str, Callable[[float], TopLevel]]] = {
    "names down y": (
        "x",
        lambda scale: gestalt.bars(times(LAST_MONTH, scale), "Sales index", "region"),
    ),
    "over time": (
        "y",
        lambda scale: gestalt.bars(times(SALES[:3], scale), "month", "Sales index"),
    ),
    "names down y, small multiples": (
        "x",
        lambda scale: gestalt.bars(
            times(LAST_MONTH.assign(year="2026"), scale),
            "Sales index",
            "region",
            series="year",
            small_multiples=True,
        ),
    ),
    "over time, small multiples": (
        "y",
        lambda scale: gestalt.bars(
            times(SALES, scale), "month", "Sales index", series="region", small_multiples=True
        ),
    ),
}
"""Each way ``bars`` draws: the axis its lengths are read on, and a chart of them multiplied by a
number."""


@pytest.mark.parametrize("way", BARS)
def test_two_bar_charts_share_one_range_from_zero(way: str) -> None:
    length, drawn = BARS[way]

    ranges = ranges_of(gestalt.dashboard(drawn(1), drawn(3)))

    lengths = [domain for (_, channel), domain in ranges.items() if channel == length]
    assert len(lengths) >= 2
    assert all(domain == lengths[0] for domain in lengths)
    assert lengths[0][0] == 0 and lengths[0][1] >= 3 * 109


@pytest.mark.parametrize(
    "y",
    [alt.datum(100), alt.YDatum(100), alt.value(20), "Sales index", "mean(Sales index)"],
    ids=["datum", "YDatum", "value", "field", "aggregate"],
)
def test_parts_with_a_layer_of_their_own_share_their_ranges(y: Any) -> None:
    rule = alt.Chart(pd.DataFrame({"Sales index": [100]})).mark_rule().encode(y=y)
    lower = gestalt.lines(SALES[:3], "month", "Sales index") + rule
    higher = gestalt.lines(times(SALES[:3], 2), "month", "Sales index") + rule

    drawn = ranges_of(gestalt.dashboard(lower, higher))

    assert drawn[("view 1", "y")] == drawn[("view 2", "y")]
    assert drawn[("view 1", "y")][1] >= 218


def test_parts_of_different_forms_on_the_same_fields_keep_their_own_ranges() -> None:
    trend = gestalt.lines(SALES, x="month", y="Sales index", series="region")
    latest = gestalt.dots(LAST_MONTH, x="Sales index", y="region")

    whole = gestalt.dashboard(trend, latest)

    assert ranges_of(whole) == {}


def test_lines_with_and_without_series_share_their_ranges_over_every_date() -> None:
    regions = gestalt.lines(SALES, x="month", y="Sales index", series="region")
    later = SALES[SALES.region == "North"].assign(month=SALES.month + pd.DateOffset(months=2))
    north = gestalt.lines(later, x="month", y="Sales index")

    drawn = ranges_of(gestalt.dashboard(regions, north))

    assert drawn[("view 1", "x")] == drawn[("view 2", "x")]
    assert drawn[("view 1", "y")] == drawn[("view 2", "y")]


def test_the_rows_of_two_bullet_graphs_keep_their_own_ranges() -> None:
    first = gestalt.bullet(
        KPIS, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"]
    )
    second = gestalt.bullet(
        KPIS.assign(kpi=["Orders", "Returns"]),
        x="actual",
        y="kpi",
        target="goal",
        ranges=["poor", "fair", "good"],
    )

    assert ranges_of(gestalt.dashboard(first, second)) == {}


def test_each_part_draws_its_own_range_frames() -> None:
    parts = [EVERY_FORM[name]() for name in ("lines", "scatter", "histogram")]

    whole = gestalt.dashboard(*parts)

    drawn = layout.frames(layout.scene(layout.fitted(whole.to_dict(), 390)))
    assert sorted(frame.axis for frame in drawn) == ["x", "x", "y"]  # scatter's two, histogram's
    assert all(frame.end > frame.start for frame in drawn)


def test_a_renamed_range_frame_takes_a_name_no_other_part_has() -> None:
    three = pd.DataFrame(
        {
            "region": ["North"] * 2 + ["South"] * 2 + ["West"] * 2,
            "Sales index": [100, 104, 97, 95, 102, 108],
            "Margin": [10, 12, 8, 7, 11, 13],
        }
    )
    multiples = gestalt.scatter(
        three, x="Sales index", y="Margin", series="region", small_multiples=True
    )  # its panels' frames are named gestalt_range_frame_x_0, _x_1, _x_2
    parts = [EVERY_FORM["scatter"](), EVERY_FORM["histogram"](), multiples]

    whole = gestalt.dashboard(*parts)

    drawn = layout.frames(layout.scene(layout.fitted(whole.to_dict(), 390)))
    assert all(frame.end > frame.start for frame in drawn)


def test_every_form_and_its_small_multiples_make_one_dashboard() -> None:
    multiples = [
        gestalt.lines(SALES, x="month", y="Sales index", series="region", small_multiples=True),
        gestalt.scatter(SALES, x="Sales index", y="Sales index", series="region",
                        small_multiples=True),
        gestalt.histogram(SALES, x="Sales index", series="region", small_multiples=True),
    ]  # fmt: skip

    whole = gestalt.dashboard(*(drawn() for drawn in EVERY_FORM.values()), *multiples)

    assert gestalt.check(whole, widths=[390, 1280]) == []


def test_dashboard_refuses_parts_that_draw_no_plot() -> None:
    lines = gestalt.lines(pd.DataFrame({"day": [1, 2], "sales": [3, 4]}), "day", "sales")

    with pytest.raises(gestalt.GestaltError, match="these draw none"):
        gestalt.dashboard(lines.properties(width=-5))
