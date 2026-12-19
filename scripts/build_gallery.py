"""Build a one-page gallery of what gestalt does, as live Vega-Lite charts.

    python scripts/build_gallery.py                        # writes build/gallery/index.html
    python scripts/build_gallery.py OUT.html               # or anywhere else
    python scripts/build_gallery.py --images docs/images   # the README's static images instead

The page shows the same charts under Altair's default theme and under gestalt, what color-blind
readers see of each categorical palette, every palette on both backgrounds with its check()
result, and one chart of each kind on light and dark. The data is synthetic and seeded, so the
page is the same on every run. Charts render in the browser with Vega from a CDN, with tooltips.

GitHub shows no JavaScript in a README, so ``--images`` renders a few of the same charts to PNG
with vl-convert for the README; the live page is deployed to GitHub Pages by
.github/workflows/pages.yml.
"""

import argparse
import html
import json
import math
import random
import re
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import cache, partial
from itertools import combinations
from pathlib import Path
from typing import Any, NamedTuple

import altair as alt
import pandas as pd
import vl_convert as vlc
from coloraide import Color

import gestalt
from gestalt import check, layout
from gestalt.palettes import (
    BACKGROUND_COLORS,
    Palette,
    categorical,
    diverging,
    sequential,
)
from gestalt.theme import INK, active_background

OUT = Path(__file__).parents[1] / "build" / "gallery" / "index.html"

# The versions Altair 5.5 targets (alt.VEGALITE_VERSION), newest matching releases of the others.
VEGA = "https://cdn.jsdelivr.net/npm/vega@5.33.1/build/vega.min.js"
VEGA_LITE = "https://cdn.jsdelivr.net/npm/vega-lite@5.20.1/build/vega-lite.min.js"
VEGA_EMBED = "https://cdn.jsdelivr.net/npm/vega-embed@6.29.0/build/vega-embed.min.js"

TABLEAU10 = Palette(
    name="tableau10",
    kind="categorical",
    colors=(
        "#4c78a8",
        "#f58518",
        "#e45756",
        "#72b7b2",
        "#54a24b",
        "#eeca3b",
        "#b279a2",
        "#ff9da6",
        "#9d755d",
        "#bab0ac",
    ),  # fmt: skip
    background="light",
    source="Vega's default categorical scheme",
)
VISIONS = {"protan": "machado", "deutan": "machado", "tritan": "brettel"}
REGIONS = ["North", "South", "East", "West", "Central"]
LAYOUT_WIDTHS = [390, 1280]  # a phone and a desktop


# --- sample data -----------------------------------------------------------------------------


def regions_by_month() -> list[dict[str, Any]]:
    rng = random.Random(7)
    rows = []
    for region in REGIONS:
        level = rng.uniform(80, 120)
        for m in range(24):
            level += rng.gauss(0.8, 4)
            month = f"{2025 + m // 12}-{m % 12 + 1:02d}-01"
            rows.append({"region": region, "month": month, "index": round(level, 1)})
    return rows


def activity_by_hour() -> list[dict[str, Any]]:
    rng = random.Random(11)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    rows = []
    for d, day in enumerate(days):
        for hour in range(24):
            work = 60 if d < 5 and 8 <= hour <= 18 else 0
            evening = 35 if 19 <= hour <= 22 else 0
            weekend = 30 if d >= 5 and 10 <= hour <= 20 else 0
            visits = 5 + work + evening + weekend + rng.uniform(0, 15)
            rows.append({"day": day, "hour": hour, "visits": round(visits)})
    return rows


def anomaly_by_month() -> list[dict[str, Any]]:
    rng = random.Random(3)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    rows = []
    for year in range(2015, 2027):
        for month in months:
            anomaly = (year - 2020.5) * 0.25 + rng.gauss(0, 0.6)
            rows.append({"year": str(year), "month": month, "anomaly": round(anomaly, 2)})
    return rows


def survey_answers() -> list[dict[str, Any]]:
    rng = random.Random(5)
    levels = ["Very poor", "Poor", "Fair", "Good", "Very good"]
    rows = []
    for feature in ["Search", "Checkout", "Reviews", "Delivery", "Returns", "Support"]:
        weights = [rng.uniform(0.2, 1) * (1 + i * rng.uniform(0, 0.8)) for i in range(5)]
        total = sum(weights)
        for level, w in zip(levels, weights, strict=True):
            rows.append({"feature": feature, "answer": level, "share": round(w / total, 3)})
    return rows


# --- charts -----------------------------------------------------------------------------------

LEVELS = ["Very poor", "Poor", "Fair", "Good", "Very good"]


def ends_top_to_bottom(rows: list[dict[str, Any]], field: str, value: str) -> list[str]:
    """The series in the order their lines end, top to bottom: the legend order that matches
    them (Huestegge & Philipp, 2011)."""
    last = {row[field]: row[value] for row in rows}  # rows run in time order
    return sorted(last, key=lambda name: -last[name])


def line_chart() -> alt.Chart:
    rows = regions_by_month()
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X("month:T", title=None),
            y=alt.Y("index:Q", title="Sales index", scale=alt.Scale(zero=False)),
            color=alt.Color(
                "region:N", title="Region", sort=ends_top_to_bottom(rows, "region", "index")
            ),
            tooltip=["region:N", alt.Tooltip("month:T", format="%b %Y"), "index:Q"],
        )
        .properties(width="container", height=240)
    )
    return chart


def heatmap() -> alt.Chart:
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(activity_by_hour()))
        .mark_rect()
        .encode(
            x=alt.X("hour:O", title="Hour"),
            y=alt.Y("day:O", title=None, sort=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]),
            color=alt.Color("visits:Q", title="Visits"),
            tooltip=["day:O", "hour:O", "visits:Q"],
        )
        .properties(width="container", height=200)
    )
    return chart


def anomaly_map() -> alt.Chart:
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(anomaly_by_month()))
        .mark_rect()
        .encode(
            x=alt.X("month:O", title=None, sort=None),
            y=alt.Y("year:O", title=None),
            color=alt.Color(
                "anomaly:Q",
                title="°C vs mean",
                scale=alt.Scale(type="linear", domainMid=0, reverse=True),  # warm is red
            ),
            tooltip=["year:O", "month:O", "anomaly:Q"],
        )
        .properties(width="container", height=240)
    )
    return chart


def survey_bars() -> alt.Chart:
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(survey_answers()))
        .mark_bar()
        .encode(
            y=alt.Y("feature:N", title=None),
            x=alt.X(
                "share:Q", title="Share of answers", stack="normalize", axis=alt.Axis(format="%")
            ),
            color=alt.Color("answer:O", title="Answer", sort=LEVELS),
            order=alt.Order("rank:Q"),
            tooltip=["feature:N", "answer:O", alt.Tooltip("share:Q", format=".0%")],
        )
        .transform_calculate(rank=f"indexof({json.dumps(LEVELS)}, datum.answer)")
        .properties(width="container", height=200)
    )
    return chart


def kpis() -> pd.DataFrame:
    """Four KPIs, each with its actual value, its goal and the tops of its poor, fair and good
    ranges."""
    return pd.DataFrame(
        [
            {
                "kpi": "Revenue ($k)",
                "actual": 270,
                "goal": 250,
                "poor": 150,
                "fair": 225,
                "good": 300,
            },
            {"kpi": "Profit (%)", "actual": 22.5, "goal": 27, "poor": 20, "fair": 25, "good": 30},
            {
                "kpi": "New customers",
                "actual": 1700,
                "goal": 1550,
                "poor": 1400,
                "fair": 1700,
                "good": 2000,
            },
            {
                "kpi": "Satisfaction",
                "actual": 4.1,
                "goal": 4.4,
                "poor": 3.5,
                "fair": 4.25,
                "good": 5,
            },
        ]
    )


def quarterly_sales() -> list[dict[str, Any]]:
    """Four regions over six quarters; East and North end three units apart, so names written at
    their ends collide."""
    quarters = ["2026-01-01", "2026-04-01", "2026-07-01", "2026-10-01", "2027-01-01", "2027-04-01"]
    series = {"East": (40, 46, 50, 49, 53, 55), "North": (58, 55, 54, 56, 55, 58)}
    series |= {"South": (30, 34, 33, 38, 41, 44), "West": (70, 72, 69, 74, 77, 80)}
    return [
        {
            "region": region,
            "quarter": quarter,
            "sales": sales,
            "last": quarter == quarters[-1],
        }
        for region, values in series.items()
        for quarter, sales in zip(quarters, values, strict=True)
    ]


def quarterly_lines() -> alt.Chart:
    """Four regions' sales by quarter, whose ends East and North share (``quarterly_sales``)."""
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(quarterly_sales()))
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X("quarter:T", title=None),
            y=alt.Y("sales:Q", title="Sales ($k)"),
            color="region:N",
        )
        .properties(width="container", height=200)
    )
    return chart


def names_by_hand() -> alt.LayerChart:
    """Lines named at their ends the plain Altair way: a text layer on each series' last row, at
    its own value, so names of lines ending close together collide. The names are in ink, as a
    hand-written label usually is."""
    lines = quarterly_lines().encode(color=alt.Color("region:N", legend=None))
    names = (
        quarterly_lines()
        .transform_filter("datum.last")
        .mark_text(align="left", dx=4)
        .encode(text="region:N", color=alt.value(INK[active_background()]))
    )
    result: alt.LayerChart = lines + names
    return result


def alphabetical_legend() -> alt.Chart:
    """The gallery's line chart with Altair's default legend order: alphabetical."""
    return line_chart().encode(color=alt.Color("region:N", title="Region"))


def names_by_lines() -> Any:
    """The same lines drawn by ``gestalt.lines()``, which moves colliding names apart."""
    sales = pd.DataFrame(quarterly_sales()).drop(columns="last")
    sales["quarter"] = pd.to_datetime(sales["quarter"])
    return gestalt.lines(
        sales.rename(columns={"sales": "Sales ($k)"}), "quarter", "Sales ($k)", "region"
    )


def small_multiples(spacing: int | None) -> alt.FacetChart:
    """One small line chart per region on shared scales (Tufte, *Envisioning Information*), with
    Vega-Lite's spacing between Panels or the ``spacing`` given."""
    panel = (
        alt.Chart(pd.DataFrame(regions_by_month()))
        .mark_line(strokeWidth=1.5)
        .encode(
            x=alt.X("month:T", title=None, axis=alt.Axis(format="%Y", tickCount="year")),
            y=alt.Y("index:Q", title=None),
        )
    )
    settings = {} if spacing is None else {"spacing": spacing}
    result: alt.FacetChart = panel.properties(width=100, height=70).facet(
        facet=alt.Facet("region:N", title=None), columns=3, **settings
    )
    return result


def layout_verdict(make: Callable[[], Any], theme: str = gestalt.THEME_NAME) -> str:
    """The chart's check() result under the theme, at the gallery's phone and desktop widths if it
    fills its container, as HTML."""
    with themed(theme):
        chart = make()
        problems = gestalt.check(chart, widths=LAYOUT_WIDTHS)
        sized = layout.fills_container(chart.to_dict())  # else measured as drawn
    at = f"check() at {' and '.join(map(str, LAYOUT_WIDTHS))}px" if sized else "check()"
    if not problems:
        return f'<p class="verdict ok">{at}: no problems</p>'
    widths: dict[tuple[str, tuple[str, ...], float, float], list[str]] = {}
    for p in problems:
        at_width = [] if p.width is None else [str(p.width)]
        widths.setdefault((p.rule, p.items, p.measured, p.threshold), []).extend(at_width)
    found = "".join(
        f"<br>{rule}: {VERDICTS[rule](tuple(map(html.escape, items)), measured, threshold)}"
        + (f" at {' and '.join(at_widths)}px" if at_widths else "")
        for (rule, items, measured, threshold), at_widths in widths.items()
    )
    return f'<p class="verdict bad">{at}:{found}</p>'


Verdict = Callable[[tuple[str, ...], float, float], str]

# How each layout rule reads in the gallery, from the problem's items, measured value and
# threshold.
VERDICTS: dict[str, Verdict] = {
    "overlap": lambda items, measured, _: f"{items[0]} and {items[1]} overlap by {measured:g}px",
    "label proximity": lambda items, measured, needed: (
        f"{items[0]} is only {measured:g}× as far from {items[1]} as from its own mark "
        f"(needs {needed:g}×)"
    ),
    "panel alignment": lambda items, measured, needed: (
        f"the edges of {items[0]} and {items[1]} differ by {measured:g}px (at most {needed:g}px)"
    ),
    "gutter": lambda items, measured, needed: (
        f"the gutter between {items[0]} and {items[1]} is {measured:g}× the widest spacing "
        f"inside a panel (needs {needed:g}×)"
    ),
    "label contrast": lambda items, measured, needed: (
        f"{items[0]} stands only {measured:g}:1 against the background (needs {needed:g}:1)"
    ),
    "legend order": lambda items, measured, _: (
        f"{measured:g} entries are out of the order the lines end: sort the legend "
        f"{', '.join(items)}"
    ),
    "shared scales": lambda items, _, __: (
        f"the panels have independent {items[0]} scales, so they cannot be compared by position"
    ),
    "panel height": lambda items, measured, needed: (
        f"{items[0]} is only {measured:g}px tall (needs {needed:g}px)"
    ),
    "range frame": lambda items, measured, needed: (
        f"the {items[0]} misses the data's extent by {measured:g}px (allows {needed:g}px)"
    ),
}


def region_sales() -> pd.DataFrame:
    """Five regions' monthly sales index over two years."""
    sales = pd.DataFrame(regions_by_month()).rename(columns={"index": "Sales index"})
    sales["month"] = pd.to_datetime(sales["month"])
    return sales


def last_month() -> pd.DataFrame:
    """``sales`` in its last month only."""
    sales = region_sales()
    last: pd.DataFrame = sales[sales["month"] == sales["month"].max()]
    return last


def last_quarter() -> pd.DataFrame:
    """``sales`` in its last three months, each month as text, such as "December 2026"."""
    sales = region_sales()
    last: pd.DataFrame = sales[sales["month"] >= sorted(sales["month"].unique())[-3]]
    return last.assign(month=last["month"].dt.strftime("%B %Y"))


def city_ratings() -> pd.DataFrame:
    """Six cities' ratings over three years."""
    cities = ["Oslo", "Lima", "Pune", "Accra", "Hanoi", "Quito"]
    ratings = [3, 8, 5, 6.5, 4, 7, 3.5, 7.2, 5.6, 6, 4.8, 7.4, 4.1, 6.8, 6.2, 5.5, 5.3, 7.9]
    years = [year for year in ("2025", "2026", "2027") for _ in cities]
    return pd.DataFrame({"city": cities * 3, "year": years, "rating": ratings})


STORES = ["Leeds", "York", "Hull", "Bath", "Derby", "Ely", "Wells", "Ripon"]


def store_sales() -> pd.DataFrame:
    """Eight stores' monthly sales index over a year: more series than the palette has colors."""
    months = pd.date_range("2027-01-01", periods=12, freq="MS")
    return pd.DataFrame(
        {
            "month": month,
            "store": store,
            "Sales index": 100 + 20 * math.sin(m / 1.8 + i * 0.8) + m * (i - 3.5),
        }
        for i, store in enumerate(STORES)
        for m, month in enumerate(months)
    )


def car_weights() -> pd.DataFrame:
    """Thirty cars' weight and fuel economy, ten from each of three makers."""
    rows = []
    for m, maker in enumerate(["Aster", "Borealis", "Corvo"]):
        for i in range(10):
            weight = 1.2 + 0.35 * m + 0.17 * i + 0.08 * math.sin(3 * i + m)
            mpg = 52 - 9 * weight + 2.5 * math.cos(2 * i + 5 * m) - 1.5 * m
            rows.append({"maker": maker, "Weight (t)": round(weight, 2), "mpg": round(mpg, 1)})
    return pd.DataFrame(rows)


def region_years() -> pd.DataFrame:
    """Each region's sales index in 2020 and 2025: two cross, two finish close together."""
    rows = {"North": (64, 81), "East": (112, 131), "South": (96, 88), "West": (140, 98)}
    return pd.DataFrame(
        {"year": year, "region": region, "Sales index": values[i]}
        for region, values in rows.items()
        for i, year in enumerate([2020, 2025])
    )


def trip_times() -> pd.DataFrame:
    """Three hundred and sixty bus trips' durations, in minutes: most near half an hour."""
    return pd.DataFrame(
        {
            "Trip (min)": round(
                18
                + 6 * line
                + 9 * math.sin(i * 1.7 + line) ** 2
                + 7 * math.cos(i * 0.37) * (i % 5 == 0)
                + (i % 11) * 0.8,
                1,
            )
        }
        for line in range(3)
        for i in range(120)
    )


def two_stores() -> pd.DataFrame:
    """``stores`` for Leeds and York only."""
    sales = store_sales()
    return sales[sales["store"].isin(["Leeds", "York"])]


DATA: dict[str, Callable[[], pd.DataFrame]] = {
    "sales": region_sales,
    "last_month": last_month,
    "last_quarter": last_quarter,
    "stores": store_sales,
    "two_stores": two_stores,
    "ratings": city_ratings,
    "cars": car_weights,
    "years": region_years,
    "trips": trip_times,
    "kpis": kpis,
}
"""The data frames the Form examples draw, by the name their line of code uses."""

EXAMPLES: dict[str, str] = {
    "labelled": 'gestalt.lines(sales, x="month", y="Sales index", series="region")',
    "focus-one": (
        'gestalt.lines(sales, x="month", y="Sales index", series="region", highlight="East")'
    ),
    "focus-two": (
        'gestalt.lines(sales, x="month", y="Sales index", series="region", '
        'highlight=["West", "East"])'
    ),
    "multiples": (
        'gestalt.lines(sales, x="month", y="Sales index", series="region", small_multiples=True)'
    ),
    "too-many": 'gestalt.lines(stores, x="month", y="Sales index", series="store")',
    "bars-multiples": (
        'gestalt.bars(last_quarter, x="Sales index", y="region", series="month", '
        'highlight="December 2026", small_multiples=True)'
    ),
    "bars-over-time": (
        'gestalt.bars(two_stores, x="month", y="Sales index", series="store", small_multiples=True)'
    ),
    "bars": 'gestalt.bars(last_month, x="Sales index", y="region", highlight="East")',
    "dots": 'gestalt.dots(ratings, x="rating", y="city", series="year")',
    "scatter": 'gestalt.scatter(cars, x="Weight (t)", y="mpg", series="maker")',
    "slope": 'gestalt.slope(years, x="year", y="Sales index", series="region")',
    "histogram": 'gestalt.histogram(trips, x="Trip (min)")',
    "bullet": (
        'gestalt.bullet(kpis, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"])'
    ),
}
"""Each Form example as the one line of code the gallery runs to draw it and prints under it."""


@cache
def frames() -> dict[str, pd.DataFrame]:
    """The ``DATA``, each frame made once: the Forms copy what they change."""
    return {name: make() for name, make in DATA.items()}


def run(code: str) -> Any:
    """What a Form example's line of code returns, run with ``gestalt`` and the ``DATA``."""
    return eval(code, {"gestalt": gestalt, **frames()})


def run_quietly(code: str) -> Any:
    """The chart a Form example's line of code draws, its FallbackWarning, if any, silenced:
    the page quotes it."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", gestalt.FallbackWarning)
        return run(code)


def described(make: Callable[[], pd.DataFrame]) -> str:
    """The first paragraph of a data frame's docstring as HTML, its ``names`` as code."""
    first = html.escape((make.__doc__ or "").split("\n\n")[0])
    return re.sub(r"``(.+?)``", r"<code>\1</code>", " ".join(first.split()))


def data_table() -> str:
    """What each name the Form examples' code uses holds, as an HTML table."""
    rows = "".join(
        f"<tr><th><code>{html.escape(name)}</code></th>"
        f"<td>{described(make)}"
        f"<small>{html.escape(', '.join(map(str, frame.columns)))} · {len(frame)} rows</small>"
        "</td></tr>"
        for (name, make), frame in zip(DATA.items(), frames().values(), strict=True)
    )
    return (
        '<div class="scroll"><table class="grid data"><thead><tr><th>Name</th>'
        f"<th>What it holds</th></tr></thead><tbody>{rows}</tbody></table></div>"
    )


def store_warning(theme: str) -> str:
    """The FallbackWarning the eight stores' example gives under the named theme."""
    with themed(theme), warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", gestalt.FallbackWarning)
        run(EXAMPLES["too-many"])
    return str(caught[0].message)


@contextmanager
def themed(theme: str) -> Iterator[None]:
    """Enable the named Altair theme for the block, then return to Altair's default."""
    alt.theme.enable(theme)
    try:
        yield
    finally:
        alt.theme.enable("default")


def spec(make: Callable[[], Any], theme: str) -> dict[str, Any]:
    """The Vega-Lite spec of the chart ``make`` builds under the named Altair theme. The theme is
    on while the chart is built, because gestalt's helpers read its background as they build."""
    with themed(theme):
        result: dict[str, Any] = make().to_dict()
    if result.get("width") == "container":
        # Fit the whole chart, legend and axis labels included, inside its panel. By default Vega
        # sizes only the plot to the container and adds the legend outside it, so the chart's
        # background spills past the panel's right edge.
        result["autosize"] = {"type": "fit", "contains": "padding"}
    return result


# --- color-blind view ------------------------------------------------------------------------


def simulate(color: str, vision: str | None) -> str:
    if vision is None:
        return color
    seen = Color(color).filter(vision, method=VISIONS[vision]).clip()
    return str(seen.convert("srgb").to_string(hex=True))


def min_separation(colors: tuple[str, ...], vision: str | None) -> float:
    seen = [Color(simulate(c, vision)) for c in colors]
    return min(a.delta_e(b, method="2000") for a, b in combinations(seen, 2))


# --- page -------------------------------------------------------------------------------------


def swatches(colors: tuple[str, ...] | list[str], bg: str | None = None) -> str:
    cells = "".join(
        f'<i style="background:{html.escape(c)}" title="{html.escape(c)}"></i>' for c in colors
    )
    style = f' style="background:{html.escape(bg)}"' if bg else ""
    return f'<div class="sw"{style}>{cells}</div>'


def chart_div(key: str, dark: bool = False, fixed: bool = False) -> str:
    """A chart drawn on one background whichever the page shows: light unless ``dark``.

    Vega sizes a container-width chart from its element's full width, padding included, so it
    draws into an unpadded box inside the padded panel. A fixed-width chart (a facet) scrolls
    inside its panel on a narrow screen instead of spilling out of it."""
    cls = "chart dark" if dark else "chart light"
    if fixed:
        cls += " fixed"
    return f'<div class="{cls}"><div class="vis" data-spec="{html.escape(key)}"></div></div>'


def variant(key: str, dark: bool) -> str:
    """The key of a chart's spec on one background."""
    return f"{key}-dark" if dark else f"{key}-light"


def toggled_div(key: str, fixed: bool = False) -> str:
    """A chart drawn on the background the page shows: its light and its dark spec, swapped by
    the theme toggle."""
    cls = "chart fixed" if fixed else "chart"
    light, dark = html.escape(variant(key, False)), html.escape(variant(key, True))
    return (
        f'<div class="{cls}"><div class="vis" data-light="{light}" data-dark="{dark}"></div></div>'
    )


class Section(NamedTuple):
    """One section of the page, listed once in the sidebar under its part of the page."""

    part: str
    anchor: str
    name: str
    body: str
    title: str = ""
    """The section's heading, when longer than its name in the sidebar."""


def sidebar(sections: list[Section]) -> str:
    """The sidebar's links, under each part's heading, in the order of the page."""
    parts: dict[str, list[Section]] = {}
    for section in sections:
        parts.setdefault(section.part, []).append(section)
    return "".join(
        f"<h4>{html.escape(part)}</h4><ul>"
        + "".join(f'<li><a href="#{s.anchor}">{html.escape(s.name)}</a></li>' for s in in_part)
        + "</ul>"
        for part, in_part in parts.items()
    )


def page_sections(sections: list[Section]) -> str:
    """Each section under its anchor, its heading a link to it, each part's first section after
    the part's name."""
    out, part = [], ""
    for s in sections:
        if s.part != part:
            part = s.part
            out.append(f'<p class="part">{html.escape(part)}</p>')
        out.append(
            f'<section id="{s.anchor}"><h2><a href="#{s.anchor}">'
            f"{html.escape(s.title or s.name)}</a></h2>{s.body}</section>"
        )
    return "\n".join(out)


KINDS: dict[str, tuple[str, str, Callable[[], Any]]] = {
    "lines": ("Categorical", "Five regions, one Okabe–Ito color each", line_chart),
    "heat": ("Sequential", "Visits by hour: viridis, low values near the background", heatmap),
    "anomaly": ("Diverging", "Temperature vs mean: neutral middle, matched arms", anomaly_map),
    "survey": ("Ordinal", "Ordered answers sample the sequential ramp evenly", survey_bars),
}
GALLERY: dict[str, Callable[[], Any]] = {
    **{key: make for key, (_, _, make) in KINDS.items()},
    **{key: partial(run_quietly, code) for key, code in EXAMPLES.items()},
}
"""gestalt's own charts, each shown on light and dark with its check() result. Every one must pass
(tests/test_spacing.py); the layout-check examples that fail on purpose are not here."""
LAYOUT_EXAMPLES: dict[str, Callable[[], Any]] = {
    "after": line_chart,
    "labels-collide": names_by_hand,
    "labels-apart": names_by_lines,
    "legend-alphabetical": alphabetical_legend,
    "legend-ordered": line_chart,
    "panels-touching": lambda: small_multiples(spacing=0),
    "panels-apart": lambda: small_multiples(spacing=None),
}
"""The charts the Start and Layout check sections compare, some failing check() on purpose."""
GESTALT_THEMES = ((False, gestalt.THEME_NAME), (True, gestalt.DARK_THEME_NAME))
ALTAIR_THEMES = ((False, "default"), (True, "dark"))


def build() -> str:
    # Every chart on both backgrounds, for the toggle: Altair's own themes before gestalt.
    specs = {variant("before", dark): spec(line_chart, theme) for dark, theme in ALTAIR_THEMES}
    verdicts: dict[str, str] = {}
    for key, make in (GALLERY | LAYOUT_EXAMPLES).items():
        for dark, theme in GESTALT_THEMES:
            specs[variant(key, dark)] = spec(make, theme)
            verdicts[variant(key, dark)] = layout_verdict(make, theme)

    def shown(key: str, dark: bool = False, fixed: bool = False) -> str:
        return f"<div>{chart_div(key, dark, fixed)}{verdicts[key]}</div>"

    def toggled(key: str, fixed: bool = False) -> str:
        """The chart on the page's background, the line of code that drew it if it is a Form
        example, and the check() result for each background."""
        code = EXAMPLES.get(key)
        shown_code = (
            "" if code is None else f'<pre class="code"><code>{html.escape(code)}</code></pre>'
        )
        return (
            f"<div>{toggled_div(key, fixed)}{shown_code}"
            f'<div class="only-light">{verdicts[variant(key, False)]}</div>'
            f'<div class="only-dark">{verdicts[variant(key, True)]}</div></div>'
        )

    # What color-blind readers see.
    cvd_rows = []
    for palette, label in [(TABLEAU10, "Altair / Vega default"), (categorical(), "gestalt")]:
        cells = []
        for vision in (None, "protan", "deutan", "tritan"):
            seen = [simulate(c, vision) for c in palette.colors]
            delta = min_separation(palette.colors, vision)
            cls = ' class="bad"' if delta < 10 else ""
            cells.append(f"<td>{swatches(seen)}<span{cls}>closest pair ΔE {delta:.1f}</span></td>")
        cvd_rows.append(f"<tr><th>{html.escape(label)}</th>{''.join(cells)}</tr>")

    # Every palette with its check() result.
    palette_rows = []
    for p in (
        categorical(),
        sequential(),
        diverging(),
        categorical(dark=True),
        sequential(dark=True),
        diverging(dark=True),
        TABLEAU10,
    ):
        problems = check(p)
        verdict = (
            '<span class="ok">passes every check</span>'
            if not problems
            else f'<span class="bad">{len(problems)} problems</span>'
        )
        palette_rows.append(
            f"<tr><th>{html.escape(p.name)}<small>{html.escape(p.kind)} · "
            f"{html.escape(p.background)}</small></th>"
            f"<td>{swatches(p.colors, BACKGROUND_COLORS[p.background])}</td>"
            f"<td>{verdict}<small>{html.escape(p.source)}</small></td></tr>"
        )

    tableau_problems = len(check(TABLEAU10))
    worst_default = min(min_separation(TABLEAU10.colors, v) for v in VISIONS)
    worst_gestalt = min(min_separation(categorical().colors, v) for v in VISIONS)

    kind_sections = "".join(
        f"<div class=pair><h3>{html.escape(title)}<small>{html.escape(note)}</small></h3>"
        f"<div class=two>{shown(variant(key, False))}{shown(variant(key, True), dark=True)}</div>"
        "</div>"
        for key, (title, note, _) in KINDS.items()
    )

    sections = [
        Section(
            "Start",
            "one-line",
            "One line of code changes the whole chart",
            f"""<p>The same Altair chart, before and after <code>gestalt.use_theme()</code>. The
frame, gridlines and tick marks go; axes drop to a quiet gray; the five regions take
color-blind-safe colors.</p>
<div class="two">
<div class="panel"><h3>Altair default</h3>{toggled_div("before")}</div>
<div class="panel"><h3>gestalt</h3>{toggled_div("after")}</div>
</div>""",
        ),
        Section(
            "Start",
            "color-blind",
            "What color-blind readers see",
            f"""<p>Each palette as seen with normal vision and under simulated protanopia,
deuteranopia and tritanopia. gestalt keeps every pair at least ΔE2000 10 apart; the default
palette has pairs that become nearly the same color.</p>
<div class="scroll"><table class="grid">
<thead><tr><th>Palette</th><th>Normal vision</th><th>Protan</th><th>Deutan</th><th>Tritan</th></tr></thead>
<tbody>{"".join(cvd_rows)}</tbody>
</table></div>""",
        ),
        Section(
            "Forms",
            "lines",
            "Lines",
            f"""<p>Each example below is the one line of code under its chart, run on these data frames
(pandas), with <code>import gestalt</code>:</p>
{data_table()}
<p><code>gestalt.lines()</code> builds the chart from the data and checks it before returning
it. Each line is named at its end,
in place of a legend (Wilke), in its line's hue, darkened or lightened just enough to read as
text. When the names cannot all be placed legibly, it draws a legend in the order the lines end
instead and warns with a <code>FallbackWarning</code>.</p>
{toggled("labelled")}""",
        ),
        Section(
            "Forms",
            "highlight",
            "Highlight",
            f"""<p><code>highlight=</code> draws the chosen series in the highlight and the rest in context gray, thinner, underneath (Few). Several series take the
categorical colors in the order their lines end. Every line keeps its name.</p>
<div class="two">{toggled("focus-one")}{toggled("focus-two")}</div>""",
            title="Highlight: the series that matter, in color",
        ),
        Section(
            "Forms",
            "small-multiples",
            "Small multiples",
            f"""<p><code>small_multiples=True</code> draws one compact row per region on shared
scales, so the rows compare, with each line's lowest, highest and last values marked: Tufte's sparklines, drawn to be compared (ADR 0007).</p>
{toggled("multiples")}
<p>Eight stores asked for without <code>small_multiples=True</code>: more series than the palette
has colors, so gestalt draws small multiples instead and warns:
<q class="only-light">{html.escape(store_warning(gestalt.THEME_NAME))}</q><q
class="only-dark">{html.escape(store_warning(gestalt.DARK_THEME_NAME))}</q></p>
{toggled("too-many")}
<p><code>gestalt.bars()</code> draws a <code>series</code> as small multiples in the same pattern:
each series named at its left, in context gray unless highlighted, on shared scales.
Horizontal bars, one panel per month, December in Focus, the regions in one order in every
panel, by their median across the months:</p>
{toggled("bars-multiples")}
<p>Bars over time become compact rows, Tufte's sparkbars: one per store, its numbers at the
right of the first row and the time axis under the last.</p>
{toggled("bars-over-time")}""",
        ),
        Section(
            "Forms",
            "bars",
            "Bars",
            f"""<p><code>gestalt.bars()</code>: names down y draw horizontal bars, sorted largest
first; dates along x draw vertical bars in date order (ADR 0008). Every bar starts at zero
(Cleveland &amp; McGill), and <code>highlight=</code> keeps the Highlight for the bars named.</p>
{toggled("bars")}""",
        ),
        Section(
            "Forms",
            "dots",
            "Dots",
            f"""<p><code>gestalt.dots()</code>: Cleveland's dot plot, one dot per city and year on
one scale that spans the data, rows by their median, and a legend in the order the first row's
dots sit.</p>
{toggled("dots")}""",
        ),
        Section(
            "Forms",
            "scatter",
            "Scatter plots",
            f"""<p><code>gestalt.scatter()</code>: open circles, so points that overlap stay
visible (Cleveland), each series in its categorical color and named by a legend above. Each
axis is a range frame: its line runs only from the data's lowest value to its highest, so the
frame shows the data's extent (Tufte; ADR 0009), and <code>check()</code> holds it to that.</p>
{toggled("scatter")}""",
        ),
        Section(
            "Forms",
            "slope",
            "Slopegraphs",
            f"""<p><code>gestalt.slope()</code>: Tufte's slopegraph, each region one line between
two years, named with its value at both ends, so names, numbers and slopes read at once with no
axis or legend. Names that would collide move apart.</p>
{toggled("slope")}""",
        ),
        Section(
            "Forms",
            "histogram",
            "Histograms",
            f"""<p><code>gestalt.histogram()</code>: how trip times spread, in touching bins whose
width follows the Freedman&ndash;Diaconis rule, rounded to a round number. The x axis is a range
frame from the first bin to the last, and it lies along zero, so it is the bars' baseline too.
</p>
{toggled("histogram")}""",
        ),
        Section(
            "Forms",
            "bullet",
            "Bullet graphs",
            f"""<p><code>gestalt.bullet()</code>: one measure, a target tick and gray qualitative
bands, each row on its own scale (Few). The worst range takes the gray farthest from the
background.</p>
{toggled("bullet", fixed=True)}""",
        ),
        Section(
            "Color",
            "palettes",
            "Every palette, on its own background",
            f"""<p>What <code>gestalt.check()</code> says about each palette gestalt ships, and
about Vega's default for comparison.</p>
<div class="scroll"><table class="grid">
<thead><tr><th>Palette</th><th>Colors</th><th>check()</th></tr></thead>
<tbody>{"".join(palette_rows)}</tbody>
</table></div>""",
        ),
        Section(
            "Color",
            "kinds",
            "Each kind of color, light and dark",
            f"""<p>The same chart under <code>use_theme()</code> and
<code>use_theme(dark=True)</code>, side by side whichever background the page shows.</p>
{kind_sections}""",
        ),
        Section(
            "Layout check",
            "labels",
            "Labels that collide",
            f"""<p><code>gestalt.check(chart, widths=[390, 1280])</code> has Vega lay the chart
out at a phone and a desktop width and measures where every label lands. Here East and North end
three units apart. Written at their line ends by hand, their names cover each other, and each sits
as near the other line as its own, so a reader can't tell which is which.
<code>gestalt.lines()</code> moves the two names apart, each the least it can and in the order of
their lines, and passes.</p>
<div class="two">{toggled("labels-collide")}{toggled("labels-apart")}</div>""",
        ),
        Section(
            "Layout check",
            "legend",
            "A legend in the order of the lines",
            f"""<p>Where a chart keeps its legend, readers match entries to lines faster when the
legend lists them in the order the lines end, top to bottom (Huestegge &amp; Philipp, 2011).
Altair lists them alphabetically; <code>check()</code> reports that, with the order to pass as
the color's <code>sort</code>.</p>
<div class="two">{toggled("legend-alphabetical")}{toggled("legend-ordered")}</div>""",
        ),
        Section(
            "Layout check",
            "panels",
            "Panels that run together",
            f"""<p>Small multiples read as a set of separate charts only when the gutter between
panels is clearly wider than the gaps inside one: <code>check()</code> wants at least 1.5 times
the widest gap between a plot area and its axis labels, and panels that line up within 1px. With
<code>spacing=0</code> the panels nearly touch and each line seems to run on into the next;
Vega-Lite's default spacing passes.</p>
<div class="two">{toggled("panels-touching", fixed=True)}{toggled("panels-apart", fixed=True)}</div>""",
        ),
    ]
    specs_json = json.dumps(specs).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>gestalt gallery</title>
<meta name="claude:search" content="A gallery of charts made with gestalt, a Python package that \
gives Altair and Vega-Lite charts research-based defaults. It compares the same chart under \
Altair's default theme and under gestalt, shows what color-blind readers see of each palette, and \
shows lines, bars, dot plots, scatter plots, slopegraphs, histograms, bullet graphs and small multiples, with a light and dark toggle, \
the layout check, and hover tooltips.">
<script>
// The theme before the page draws, so it does not flash: the reader's last choice, else their system's.
try {{
  document.documentElement.dataset.theme = localStorage.getItem("gestalt-theme")
    || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
}} catch (e) {{}}
</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@700&family=Red+Hat+Text:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light;--bg:light-dark(#eef1f7,#070f26);--ink:light-dark(#14213d,#e6eaf3);
--panel:light-dark(#fff,#0f1a38);--muted:light-dark(#5a6480,#9aa3bd);--line:light-dark(#d9deea,#1d2a4d);
--chart:light-dark(#fff,#1e1e1e);--band:light-dark(#fff,#0b1f4b);--band-muted:light-dark(#5a6480,#c9d3ea);
--hot:light-dark(#e0115f,#ff5c93)}}
:root[data-theme=dark]{{color-scheme:dark}}
:root[data-theme=dark] .only-light,:root[data-theme=light] .only-dark{{display:none}}
*{{box-sizing:border-box;min-width:0}}
html{{scroll-behavior:smooth}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Red Hat Text",system-ui,sans-serif;overflow-x:clip}}
h1,h2,h3{{font-family:"Red Hat Display",system-ui,sans-serif;line-height:1.05;margin:0}}
h1{{font-size:clamp(30px,4.4vw,48px);max-width:22ch}}h2{{font-size:28px;margin-bottom:6px}}h3{{font-size:20px}}
small{{display:block;color:var(--muted);font:400 14px/1.4 "Red Hat Text",sans-serif;margin-top:4px}}
.layout{{display:grid;grid-template-columns:248px minmax(0,1fr)}}
.side{{position:sticky;top:0;height:100vh;overflow-y:auto;padding:32px 16px;border-right:1px solid var(--line)}}
.side .bar{{display:flex;align-items:center;gap:8px}}
.side .brand{{font:700 22px/1 "Red Hat Display",sans-serif;color:var(--ink);text-decoration:none;margin-right:auto;padding:0 8px}}
.side h4{{font:600 12px/1 "Red Hat Text",sans-serif;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:32px 8px 8px}}
.side ul{{list-style:none;margin:0;padding:0}}
.side li a{{display:block;padding:4px 8px;border-left:2px solid transparent;color:var(--ink);text-decoration:none;font-size:15px;line-height:1.3}}
.side li a:hover{{background:var(--panel)}}
.side li a[aria-current]{{border-left-color:var(--hot);font-weight:600}}
button{{font:600 14px/1 "Red Hat Text",sans-serif;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:8px;cursor:pointer}}
#contents{{display:none}}
header{{background:var(--band);color:var(--ink);padding:32px 0;border-bottom:1px solid var(--line)}}
header p{{max-width:66ch;color:var(--band-muted);margin:16px 0 0}}
.wrap{{max-width:1040px;margin:0 auto;padding:0 32px}}
.figs{{display:flex;flex-wrap:wrap;gap:32px;margin-top:32px}}
.figs b{{display:block;font:700 34px/1 "Red Hat Display",sans-serif;color:var(--ink)}}
.figs span{{color:var(--band-muted);font-size:14px}}.figs .hot{{color:var(--hot)}}
.part{{font:600 13px/1 "Red Hat Text",sans-serif;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:64px 0 0;padding-top:16px;border-top:1px solid var(--line)}}
section{{margin:16px 0 32px;scroll-margin-top:32px}}
h2 a{{color:inherit;text-decoration:none}}h2 a:hover{{text-decoration:underline}}section>p{{max-width:70ch;margin:4px 0 16px;color:var(--muted)}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:16px}}
.panel{{background:var(--panel);border-radius:10px;padding:16px}}
.panel h3{{margin-bottom:10px}}
.chart{{background:var(--chart);border-radius:10px;padding:14px 16px;width:100%}}
.chart.light{{background:#fff}}.chart.dark{{background:#1e1e1e}}.chart.fixed{{overflow-x:auto}}
.vis{{display:block!important;width:100%}}
.pair{{margin:28px 0}}.pair h3{{margin-bottom:12px}}
.grid{{width:100%;border-collapse:collapse;background:var(--panel);border-radius:10px;overflow:hidden}}
.grid th,.grid td{{text-align:left;vertical-align:top;padding:12px 14px;border-top:1px solid var(--line)}}
.grid thead th{{border-top:0;font-size:14px;color:var(--muted);font-weight:600}}
.grid tbody th{{font-weight:600;white-space:nowrap}}
.sw{{display:flex;gap:2px;padding:6px;border-radius:6px;min-width:150px}}
.sw i{{flex:1;height:26px;border-radius:3px;min-width:8px}}
.grid td span{{display:block;font-size:14px;margin-top:6px}}
.bad{{color:var(--hot);font-weight:600}}.ok{{font-weight:600}}
.verdict{{font-size:14px;margin:8px 0 0}}
.scroll{{overflow-x:auto}}
code{{font-size:14px;overflow-wrap:anywhere}}
pre.code{{margin:8px 0 0;padding:8px 16px;background:var(--panel);border-radius:4px;white-space:pre-wrap}}
pre.code code{{font-size:13px}}
footer{{color:var(--muted);font-size:14px;padding:24px 0 48px}}
@media(max-width:860px){{
.layout{{display:block}}
.side{{position:sticky;z-index:10;height:auto;overflow:visible;padding:8px 16px;border-right:0;border-bottom:1px solid var(--line);background:var(--bg)}}
.side .brand{{padding:0}}
#contents{{display:inline-block}}
.side .links{{display:none;position:absolute;left:0;right:0;top:100%;max-height:calc(100vh - 64px);overflow-y:auto;padding:0 16px 16px;background:var(--bg);border-bottom:1px solid var(--line)}}.side.open .links{{display:block}}
.side h4{{margin-left:0}}.side li a{{padding-left:8px}}
section{{scroll-margin-top:64px}}
.wrap{{padding:0 16px}}
}}
@media(max-width:600px){{.grid th,.grid td{{padding:10px 8px}}}}
</style>
</head>
<body>
<div class="layout">
<nav class="side" aria-label="Sections">
<div class="bar"><a class="brand" href="#top">gestalt</a>
<button id="contents" type="button" aria-expanded="false">Contents</button>
<button id="theme" type="button">Dark</button></div>
<div class="links">{sidebar(sections)}</div>
</nav>
<div>
<header id="top"><div class="wrap">
<h1>Same data, less ink, and colors every reader can tell apart</h1>
<p>gestalt gives Altair charts defaults drawn from Tufte, Few, Ware and Cleveland &amp; McGill:
checked palettes, light and dark themes, a public <code>check()</code> for layout, and Forms
that build whole charts from data and check them before returning them. Hover any chart for
values.</p>
<div class="figs">
<div><b class="hot">ΔE {worst_default:.1f}</b><span>closest pair in Vega's default colors, as a color-blind reader sees it</span></div>
<div><b>ΔE {worst_gestalt:.1f}</b><span>closest pair in gestalt's, under the same simulations (floor: 10)</span></div>
<div><b>{tableau_problems}</b><span>problems <code>check()</code> finds in the default palette</span></div>
</div>
</div></header>

<main class="wrap">
{page_sections(sections)}

<footer>Sample data, generated with fixed seeds. Built by <code>python scripts/build_gallery.py</code>
with Vega-Lite 5.20.1.</footer>
</main>
</div>
</div>

<script src="{VEGA}"></script>
<script src="{VEGA_LITE}"></script>
<script src="{VEGA_EMBED}"></script>
<script>
{{
const specs = {specs_json};
const root = document.documentElement;
const views = new Map();

// Draw every chart not yet drawn on the background it needs. A toggled chart follows the page;
// the others keep their own, and their tooltip takes their background.
function draw() {{
  const dark = root.dataset.theme === "dark";
  const drawing = [];
  for (const el of document.querySelectorAll("[data-spec], [data-light]")) {{
    const key = el.dataset.spec || (dark ? el.dataset.dark : el.dataset.light);
    if (el.dataset.drawn === key) continue;
    el.dataset.drawn = key;
    const onDark = el.dataset.spec ? !!el.closest(".dark") : dark;
    views.get(el)?.finalize();
    views.delete(el);
    drawing.push(vegaEmbed(el, specs[key], {{actions: false, renderer: "svg", tooltip: {{theme: onDark ? "dark" : "light"}}}})
      .then(result => {{
        // A toggle while this chart drew asked for the other one: drop this one, keep that.
        if (el.dataset.drawn === key) views.set(el, result); else result.finalize();
      }})
      .catch(err => {{ el.textContent = "Chart failed to render: " + err.message; }}));
  }}
  return Promise.all(drawing);
}}

const themeButton = document.getElementById("theme");
function labelTheme() {{
  themeButton.textContent = root.dataset.theme === "dark" ? "Light" : "Dark";
  themeButton.setAttribute("aria-label", "Switch to the " + themeButton.textContent.toLowerCase() + " background");
}}
themeButton.addEventListener("click", () => {{
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  try {{ localStorage.setItem("gestalt-theme", root.dataset.theme); }} catch (e) {{}}
  labelTheme();
  draw();
}});
labelTheme();
// A link to a section lands on it once the charts above it have drawn and taken their height.
draw().then(() => {{
  const target = location.hash && document.getElementById(location.hash.slice(1));
  if (target) target.scrollIntoView({{behavior: "instant"}});
}});

// On a phone the sidebar folds into a bar; Contents opens it, and a link closes it.
const side = document.querySelector(".side");
const contents = document.getElementById("contents");
contents.addEventListener("click", () => {{
  contents.setAttribute("aria-expanded", String(side.classList.toggle("open")));
}});
for (const a of side.querySelectorAll(".links a")) {{
  a.addEventListener("click", () => {{ side.classList.remove("open"); contents.setAttribute("aria-expanded", "false"); }});
}}

// Mark the section in view in the sidebar: the last one whose top has passed the top quarter of
// the window, or the last section once the page is scrolled to its end; none over the header.
const links = new Map([...side.querySelectorAll(".links a")].map(a => [a.hash.slice(1), a]));
const sections = [...document.querySelectorAll("main section[id]")];
function spy() {{
  const atEnd = innerHeight + scrollY >= document.documentElement.scrollHeight - 2;
  const passed = sections.filter(s => s.getBoundingClientRect().top <= innerHeight / 4);
  const current = atEnd ? sections.at(-1) : passed.at(-1);
  for (const [id, a] of links) {{
    if (id === current?.id) a.setAttribute("aria-current", "location");
    else a.removeAttribute("aria-current");
  }}
}}
addEventListener("scroll", spy, {{passive: true}});
addEventListener("resize", spy);
spy();
}}
</script>
</body>
</html>
"""


def color_blind_swatches() -> alt.Chart:
    """Tableau10 and gestalt's categorical palette, as seen under each simulated vision."""
    rows = []
    for palette, label in [(TABLEAU10, "Altair default"), (categorical(), "gestalt")]:
        for vision in (None, "protan", "deutan", "tritan"):
            for i, color in enumerate(palette.colors):
                seen = simulate(color, vision)
                rows.append({"palette": label, "vision": vision or "normal", "i": i, "c": seen})
    chart: alt.Chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_rect(stroke=BACKGROUND_COLORS["light"], strokeWidth=2)
        .encode(
            x=alt.X("i:O", axis=None),
            y=alt.Y("palette:N", title=None, sort=["Altair default", "gestalt"]),
            color=alt.Color("c:N", scale=None),
            column=alt.Column(
                "vision:N", title=None, sort=["normal", "protan", "deutan", "tritan"]
            ),
        )
        .properties(width=150, height=60)
    )
    return chart


def write_images(folder: Path) -> list[Path]:
    """Render the README's static images: before, after and the color-blind swatches."""
    folder.mkdir(parents=True, exist_ok=True)
    images = {
        "before.png": spec(lambda: line_chart().properties(width=560), "default"),
        "after.png": spec(lambda: line_chart().properties(width=560), gestalt.THEME_NAME),
        "color-blind.png": spec(color_blind_swatches, gestalt.THEME_NAME),
    }
    written = []
    for name, chart_spec in images.items():
        path = folder / name
        path.write_bytes(vlc.vegalite_to_png(chart_spec, scale=2))
        written.append(path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", nargs="?", type=Path, default=OUT, help="the HTML file to write")
    parser.add_argument("--images", type=Path, help="write the README's PNGs here instead")
    args = parser.parse_args()
    if args.images:
        for path in write_images(args.images):
            print(path)
        return
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(build(), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
