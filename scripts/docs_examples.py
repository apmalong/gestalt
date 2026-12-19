"""The data and charts the docs site's examples and figures draw, and the README's images.

    python scripts/docs_examples.py docs/images   # re-render the README's static images

The data is synthetic and seeded, so every build draws the same charts. The docs site
(``mkdocs.yml``, ``scripts/docs_hooks.py``) gives its examples the data frames in ``DATA`` by name,
and draws the Explanation pages' figures from the charts and palettes here. GitHub shows no
JavaScript in a README, so the README's images are a few of the same charts rendered to PNG with
vl-convert.
"""

import argparse
import html
import json
import math
import random
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import cache
from itertools import combinations
from pathlib import Path
from typing import Any

import altair as alt
import pandas as pd
import vl_convert as vlc
from coloraide import Color

import gestalt
from gestalt import layout
from gestalt.palettes import (
    BACKGROUND_COLORS,
    Palette,
    categorical,
)
from gestalt.theme import INK, active_background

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
    """``line_chart`` with Altair's default legend order: alphabetical."""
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
    """The chart's check() result under the theme, at a phone's and a desktop's width if it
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

# How each layout rule reads on the docs site, from the problem's items, measured value and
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
"""The data frames the docs site's examples draw, by the name their code uses
(``scripts/docs_hooks.py``)."""


@cache
def frames() -> dict[str, pd.DataFrame]:
    """The ``DATA``, each frame made once: the Forms copy what they change."""
    return {name: make() for name, make in DATA.items()}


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


# --- swatches -------------------------------------------------------------------------------------


def swatches(colors: tuple[str, ...] | list[str], bg: str | None = None) -> str:
    cells = "".join(
        f'<i style="background:{html.escape(c)}" title="{html.escape(c)}"></i>' for c in colors
    )
    style = f' style="background:{html.escape(bg)}"' if bg else ""
    return f'<div class="sw"{style}>{cells}</div>'


KINDS: dict[str, tuple[str, str, Callable[[], Any]]] = {
    "lines": ("Categorical", "Five regions, one Okabe–Ito color each", line_chart),
    "heat": ("Sequential", "Visits by hour: viridis, low values near the background", heatmap),
    "anomaly": ("Diverging", "Temperature vs mean: neutral middle, matched arms", anomaly_map),
    "survey": ("Ordinal", "Ordered answers sample the sequential ramp evenly", survey_bars),
}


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
    parser.add_argument("folder", type=Path, help="where to write the README's PNGs")
    for path in write_images(parser.parse_args().folder):
        print(path)


if __name__ == "__main__":
    main()
