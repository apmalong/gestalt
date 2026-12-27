"""What every Form shares: its call shape, and the column names it draws."""

import inspect
import re
import subprocess
import sys
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import altair as alt
import pandas as pd
import pytest

import gestalt
from gestalt.layout import scene

TABLE = pd.DataFrame({"a": ["x", "y"], "b": [1, 2], "extra": ["p", "q"]})

POSITIONAL = {
    "lines": ("a", "b"),
    "bars": ("b", "a"),
    "dots": ("b", "a"),
    "scatter": ("b", "b"),
    "slope": ("a", "b"),
    "histogram": ("b",),
    "bullet": ("b", "a"),
}
"""Each Form's positional arguments after ``data``: its axes, ``x`` and ``y`` (``x`` alone for a
histogram)."""


def test_the_table_names_every_form() -> None:
    forms = {
        name
        for name in gestalt.__all__
        if inspect.isfunction(export := getattr(gestalt, name))
        and next(iter(inspect.signature(export).parameters), None) == "data"
    }

    assert set(POSITIONAL) == forms


@pytest.mark.parametrize("form", sorted(POSITIONAL))
def test_every_argument_after_the_axes_is_passed_by_name(form: str) -> None:
    with pytest.raises(TypeError, match=r"takes \d+ positional arguments? but \d+ were given"):
        getattr(gestalt, form)(TABLE, *POSITIONAL[form], "extra")


RENAMED = {
    "Year": "fiscal.year",
    "Sales": "sales[usd]",
    "Region": "region.name",
    "Store": "store.code: id",
    "Goal": "goal.2027",
    "Poor": "band[0]",
    "Good": "band.top",
}
"""Each plain column name, and a name for the same column that Vega-Lite would read as a path
into nested data unless the Form escapes it."""

SALES = pd.DataFrame(
    {
        "Year": [2023, 2024, 2025] * 3,
        "Sales": [20.0, 26.0, 31.0, 45.0, 41.0, 38.0, 12.0, 15.0, 22.0],
        "Region": ["West"] * 3 + ["East"] * 3 + ["North"] * 3,
        "Store": ["A", "B", "C", "D", "E", "F", "G", "H", "I"],
    }
)
LATEST = SALES[SALES["Year"] == 2025]
SCORES = pd.DataFrame(
    {
        "Store": ["A", "B"],
        "Sales": [270, 22],
        "Goal": [250, 27],
        "Poor": [150, 20],
        "Good": [300, 30],
    }
)


class Names:
    """Column names as a call writes them: plain, or each ``RENAMED``."""

    def __init__(self, renamed: bool) -> None:
        self.renamed = renamed

    def __call__(self, name: str) -> str:
        return RENAMED[name] if self.renamed else name

    def of(self, table: pd.DataFrame) -> pd.DataFrame:
        return table.rename(columns=RENAMED) if self.renamed else table


CALLS: dict[str, Callable[[Names], Any]] = {
    "lines": lambda n: gestalt.lines(
        n.of(SALES), n("Year"), n("Sales"), series=n("Region"), highlight="East"
    ),
    "lines one line": lambda n: gestalt.lines(n.of(LATEST), n("Store"), n("Sales")),
    "lines small multiples": lambda n: gestalt.lines(
        n.of(SALES), n("Year"), n("Sales"), series=n("Region"), small_multiples=True
    ),
    "bars": lambda n: gestalt.bars(n.of(LATEST), n("Sales"), n("Store"), highlight="I"),
    "bars small multiples": lambda n: gestalt.bars(
        n.of(SALES), n("Sales"), n("Store"), series=n("Region"), small_multiples=True
    ),
    "dots": lambda n: gestalt.dots(
        n.of(SALES), n("Sales"), n("Region"), series=n("Year"), highlight=2025
    ),
    "dots small multiples": lambda n: gestalt.dots(
        n.of(SALES), n("Sales"), n("Store"), series=n("Region"), small_multiples=True
    ),
    "scatter": lambda n: gestalt.scatter(
        n.of(SALES), n("Year"), n("Sales"), series=n("Region"), highlight="East"
    ),
    "scatter small multiples": lambda n: gestalt.scatter(
        n.of(SALES), n("Year"), n("Sales"), series=n("Region"), small_multiples=True
    ),
    "slope": lambda n: gestalt.slope(
        n.of(SALES[SALES["Year"] != 2024]),
        n("Year"),
        n("Sales"),
        series=n("Region"),
        highlight="East",
    ),
    "histogram": lambda n: gestalt.histogram(n.of(SALES), n("Sales")),
    "histogram small multiples": lambda n: gestalt.histogram(
        n.of(SALES), n("Sales"), series=n("Region"), highlight="East", small_multiples=True
    ),
    "bullet": lambda n: gestalt.bullet(
        n.of(SCORES), n("Sales"), n("Store"), target=n("Goal"), ranges=[n("Poor"), n("Good")]
    ),
}
"""A call to every Form, and to each one's small multiples."""


def _words(node: object) -> list[str]:
    """Every text a drawing shows, every description it gives a screen reader, and every color
    it paints."""
    if isinstance(node, list):
        return [word for item in node for word in _words(item)]
    if not isinstance(node, dict):
        return []
    found = [str(node[key]) for key in ("text", "description", "fill", "stroke") if key in node]
    return found + [word for value in node.values() for word in _words(value)]


def _drawn(call: str, renamed: bool) -> list[str]:
    chart: alt.TopLevelMixin = CALLS[call](Names(renamed))
    return _words(scene(chart.to_dict()))


@pytest.mark.parametrize("call", sorted(CALLS))
def test_any_column_name_draws_and_reads_as_written(call: str) -> None:
    expected = []
    for word in _drawn(call, renamed=False):
        for name, new in RENAMED.items():
            word = word.replace(name, new)
        expected.append(word)

    assert _drawn(call, renamed=True) == expected


REQUIRED: dict[str, dict[str, Any]] = {
    "slope": {"series": "extra"},
    "bullet": {"target": "b\\c", "ranges": ["b\\c", "b\\c"]},
}
"""The arguments a Form cannot be called without, beyond its axes."""


@pytest.mark.parametrize("form", sorted(POSITIONAL))
def test_a_column_name_with_a_backslash_is_refused(form: str) -> None:
    table = TABLE.rename(columns={"b": "b\\c"})
    axes = ["b\\c" if axis == "b" else axis for axis in POSITIONAL[form]]

    with pytest.raises(gestalt.GestaltError, match=r"'b\\\\c' holds a backslash, which Vega-Lite"):
        getattr(gestalt, form)(table, *axes, **REQUIRED.get(form, {}))


GROUPS = pd.DataFrame(
    {
        "x": [1, 2, 1, 2],
        "n": ["a", "b", "a", "b"],
        "v": [1.0, 2.0, 3.0, 4.0],
        "g": ["p", "p", None, None],
    }
)
"""Two series, ``p`` and one whose name is missing, over two points."""

WITH_SERIES: dict[str, Callable[[], Any]] = {
    "lines": lambda: gestalt.lines(GROUPS, "x", "v", series="g"),
    "bars": lambda: gestalt.bars(GROUPS, "v", "n", series="g", small_multiples=True),
    "dots": lambda: gestalt.dots(GROUPS, "v", "n", series="g"),
    "scatter": lambda: gestalt.scatter(GROUPS, "x", "v", series="g"),
    "slope": lambda: gestalt.slope(GROUPS, "x", "v", series="g"),
    "histogram": lambda: gestalt.histogram(GROUPS, "v", series="g", small_multiples=True),
}
"""A call to every Form that takes a series, naming the series ``g``."""


@pytest.mark.parametrize("form", sorted(WITH_SERIES))
def test_a_series_column_holding_missing_values_is_refused(form: str) -> None:
    refusal = f"{form}() names each series by its value: series column 'g' holds 2 missing values"

    with pytest.raises(gestalt.GestaltError, match=re.escape(f"{refusal}; fill or drop them.")):
        WITH_SERIES[form]()


@pytest.mark.parametrize("form", ["bars", "dots", "histogram", "scatter"])
def test_small_multiples_without_a_series_is_refused(form: str) -> None:
    refusal = f"{form}() draws a Panel per series: small_multiples=True was given without series="

    with pytest.raises(gestalt.GestaltError, match=re.escape(f"{refusal}; pass series=.")):
        getattr(gestalt, form)(TABLE, *POSITIONAL[form], small_multiples=True)


@pytest.mark.parametrize("form", ["histogram", "lines", "scatter"])
def test_a_highlight_without_a_series_is_refused_in_one_wording(form: str) -> None:
    refusal = f"{form}() puts a series in Focus: highlight= was given without series="

    with pytest.raises(gestalt.GestaltError, match=re.escape(f"{refusal}; pass series=.")):
        getattr(gestalt, form)(TABLE, *POSITIONAL[form], highlight="x")


class Undrawn(Names):
    """Each table with a column more, which no call draws and no Spec can hold."""

    def of(self, table: pd.DataFrame) -> pd.DataFrame:
        opened: list[Any] = [time(9, 30)] * len(table)
        return super().of(table).assign(opened=opened)


@pytest.mark.parametrize("call", CALLS)
def test_a_chart_holds_only_the_columns_it_draws(call: str) -> None:
    drawn = CALLS[call](Undrawn(renamed=False)).to_dict()

    assert drawn == CALLS[call](Names(renamed=False)).to_dict()


DAYS = [date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1)]
PRICES = [Decimal("3.10"), Decimal("5.25"), Decimal("4.50")]
AS_A_DATABASE_GIVES = pd.DataFrame({"day": DAYS, "price": PRICES})
AS_PANDAS_HOLDS = pd.DataFrame({"day": pd.to_datetime(DAYS), "price": [3.1, 5.25, 4.5]})


@pytest.mark.parametrize("form", [gestalt.lines, gestalt.bars])
def test_python_dates_and_decimals_draw_as_dates_and_numbers(form: Callable[..., Any]) -> None:
    drawn = form(AS_A_DATABASE_GIVES, "day", "price").to_dict()

    assert drawn == form(AS_PANDAS_HOLDS, "day", "price").to_dict()


def test_a_missing_decimal_is_a_missing_number() -> None:
    decimals = pd.DataFrame({"day": DAYS, "price": [Decimal("3.10"), None, Decimal("4.50")]})
    floats = pd.DataFrame({"day": pd.to_datetime(DAYS), "price": [3.1, None, 4.5]})

    drawn = gestalt.lines(decimals, "day", "price").to_dict()

    assert drawn == gestalt.lines(floats, "day", "price").to_dict()


@pytest.mark.parametrize("data", [AS_A_DATABASE_GIVES, AS_PANDAS_HOLDS], ids=["dates", "pandas"])
def test_highlight_takes_a_python_date(data: pd.DataFrame) -> None:
    drawn = gestalt.bars(data, "day", "price", highlight=date(2026, 2, 1)).to_dict()

    expected = gestalt.bars(AS_PANDAS_HOLDS, "day", "price", highlight=pd.Timestamp("2026-02-01"))
    assert drawn == expected.to_dict()


def test_a_form_leaves_the_table_it_is_given_as_it_was() -> None:
    table = AS_A_DATABASE_GIVES.copy()

    gestalt.lines(table, "day", "price")

    pd.testing.assert_frame_equal(table, AS_A_DATABASE_GIVES)


def test_python_datetimes_draw_as_dates() -> None:
    moments = pd.Series([datetime(day.year, day.month, day.day) for day in DAYS], dtype=object)

    drawn = gestalt.lines(AS_PANDAS_HOLDS.assign(day=moments), "day", "price").to_dict()

    assert drawn == gestalt.lines(AS_PANDAS_HOLDS, "day", "price").to_dict()


RATES = pd.DataFrame({"x": [1, 2] * 2, "y": [1.0, 3.0, 2.0, 5.0], "rate": [3.1, 3.1, 4.25, 4.25]})


def test_highlight_takes_a_decimal() -> None:
    decimals = RATES.assign(rate=pd.Series([Decimal(str(rate)) for rate in RATES["rate"]]))

    drawn = gestalt.lines(decimals, "x", "y", series="rate", highlight=Decimal("3.10"))

    expected = gestalt.lines(RATES, "x", "y", series="rate", highlight=3.1)
    assert drawn.to_dict() == expected.to_dict()


def test_a_highlight_that_matches_nothing_is_refused_as_it_was_given() -> None:
    with pytest.raises(
        gestalt.GestaltError, match=r"datetime\.date\(2030, 1, 1\) is not one of them"
    ):
        gestalt.bars(AS_A_DATABASE_GIVES, "day", "price", highlight=date(2030, 1, 1))


@pytest.mark.parametrize(
    ("held", "kind"),
    [
        ([time(9), time(10), time(11)], "time"),
        ([UUID(int=1), UUID(int=2), UUID(int=3)], "UUID"),
        ([b"a", b"b", None], "bytes"),
        ([Decimal(1), 2, 3], "Decimal"),
        (pd.to_timedelta([1, 2, 3], unit="h"), "Timedelta"),
        (pd.cut([1, 5, 9], 3), "Interval"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
@pytest.mark.parametrize("form", [gestalt.lines, gestalt.bars])
def test_a_drawn_column_a_spec_cannot_hold_is_refused_by_name(
    form: Callable[..., Any], held: Any, kind: str
) -> None:
    refusal = (
        rf"{form.__name__}\(\) draws text, numbers and dates: 'key' holds a value of type {kind}; "
        "convert it to one of them"
    )

    with pytest.raises(gestalt.GestaltError, match=refusal):
        form(pd.DataFrame({"key": held, "price": [3.1, 5.25, 4.5]}), "key", "price")


HOURS = pd.DataFrame(
    {
        "hour": [1, 2] * 2,
        "shop": ["a", "b"] * 2,
        "sales": [1.0, 3.0, 2.0, 4.0],
        "day": ["2026-01-01"] * 2 + ["2026-02-01"] * 2,
    }
)
"""Two series, each a day written as text."""

BY_DAY: dict[str, Callable[..., Any]] = {
    "lines": lambda data, **k: gestalt.lines(data, "hour", "sales", series="day", **k),
    "lines small multiples": lambda data, **k: gestalt.lines(
        data, "hour", "sales", series="day", small_multiples=True, **k
    ),
    "bars": lambda data, **k: gestalt.bars(
        data, "sales", "shop", series="day", small_multiples=True, **k
    ),
    "dots": lambda data, **k: gestalt.dots(data, "sales", "shop", series="day", **k),
    "scatter": lambda data, **k: gestalt.scatter(data, "hour", "sales", series="day", **k),
    "slope": lambda data, **k: gestalt.slope(data, "hour", "sales", series="day", **k),
    "histogram": lambda data, **k: gestalt.histogram(
        data, "sales", series="day", small_multiples=True, **k
    ),
}
"""A call to every Form that takes a series, drawing a series per day."""


@pytest.mark.parametrize("form", BY_DAY)
def test_a_series_of_dates_is_named_by_its_days(form: str) -> None:
    dates = HOURS.assign(day=pd.to_datetime(HOURS["day"]))

    drawn = BY_DAY[form](dates).to_dict()

    assert drawn == BY_DAY[form](HOURS).to_dict()


@pytest.mark.parametrize(
    "day",
    [date(2026, 2, 1), datetime(2026, 2, 1), pd.Timestamp("2026-02-01")],
    ids=["date", "datetime", "pandas"],
)
@pytest.mark.parametrize("form", BY_DAY)
def test_highlight_names_a_series_of_dates_by_its_date(form: str, day: date) -> None:
    dates = HOURS.assign(day=pd.to_datetime(HOURS["day"]))

    drawn = BY_DAY[form](dates, highlight=day).to_dict()

    assert drawn == BY_DAY[form](HOURS, highlight="2026-02-01").to_dict()


@pytest.mark.parametrize("day", [date(2026, 2, 1), datetime(2026, 2, 1)], ids=["date", "datetime"])
def test_a_date_highlights_its_day_in_the_time_zone_of_the_series(day: date) -> None:
    zoned = HOURS.assign(day=pd.to_datetime(HOURS["day"]).dt.tz_localize("America/New_York"))

    drawn = BY_DAY["lines"](zoned, highlight=[day]).to_dict()

    assert drawn == BY_DAY["lines"](HOURS, highlight=["2026-02-01"]).to_dict()


def test_a_highlight_that_is_no_day_of_the_series_is_refused() -> None:
    dates = HOURS.assign(day=pd.to_datetime(HOURS["day"]))

    with pytest.raises(
        gestalt.GestaltError, match=r"2030, 1, 1\) is not .* from 2026-02-01, 2026-01-01\."
    ):
        gestalt.lines(dates, "hour", "sales", series="day", highlight=date(2030, 1, 1))


@pytest.mark.parametrize(
    ("moments", "names"),
    [
        (["2026-01-01 09:30", "2026-01-01 14:00"], ["2026-01-01 09:30", "2026-01-01 14:00"]),
        (["2026-01-01 09:30:05", "2026-01-01"], ["2026-01-01 09:30:05", "2026-01-01"]),
        (
            ["2026-01-01 09:30:05.25", "2026-01-01 09:30:05.5"],
            ["2026-01-01 09:30:05.250000", "2026-01-01 09:30:05.500000"],
        ),
    ],
    ids=["minutes", "seconds beside a day", "fractions"],
)
def test_a_series_of_times_is_named_with_its_time(moments: list[str], names: list[str]) -> None:
    at = pd.to_datetime(pd.Series(moments), format="ISO8601").repeat(2).reset_index(drop=True)
    named = pd.Series(names).repeat(2).reset_index(drop=True)

    drawn = BY_DAY["lines"](HOURS.assign(day=at)).to_dict()

    assert drawn == BY_DAY["lines"](HOURS.assign(day=named)).to_dict()


def test_an_hour_the_clock_repeats_is_two_series() -> None:
    utc = pd.Series(pd.to_datetime(["2026-11-01 05:30", "2026-11-01 06:30"], utc=True)).repeat(2)
    repeated = utc.dt.tz_convert("America/New_York").reset_index(drop=True)

    drawn = BY_DAY["lines"](HOURS.assign(day=repeated)).to_dict()

    (rows,) = drawn["datasets"].values()
    assert {row["day"] for row in rows} == {
        "2026-11-01 01:30:00-04:00",
        "2026-11-01 01:30:00-05:00",
    }


def test_a_date_keeps_one_color_across_a_dashboard_whose_parts_hold_times() -> None:
    days = HOURS.assign(day=pd.to_datetime(HOURS["day"]))
    times = days.assign(day=pd.to_datetime(["2026-03-01 09:30"] * 2 + ["2026-02-01 00:00"] * 2))

    drawn = gestalt.dashboard(BY_DAY["scatter"](days), BY_DAY["scatter"](times)).to_dict()

    scales = [part["layer"][0]["encoding"]["color"]["scale"] for part in drawn["vconcat"]]
    first, second = (dict(zip(s["domain"], s["range"], strict=True)) for s in scales)
    assert first["2026-02-01"] == second["2026-02-01"]


@pytest.mark.parametrize("form", BY_DAY)
def test_a_categorical_of_dates_draws_as_its_dates(form: str) -> None:
    dates = HOURS.assign(day=pd.Categorical(pd.to_datetime(HOURS["day"])))

    drawn = BY_DAY[form](dates).to_dict()

    assert drawn == BY_DAY[form](HOURS).to_dict()


@pytest.mark.parametrize("options", [{}, {"highlight": date(2026, 2, 1)}], ids=["plain", "focus"])
def test_lines_refuses_a_series_of_dates_that_is_its_own_x(options: dict[str, Any]) -> None:
    refusal = (
        r"lines\(\) draws a line per series: 'day' is both x and the series, so each line would be "
        "one point; pass another series"
    )

    with pytest.raises(gestalt.GestaltError, match=refusal):
        gestalt.lines(AS_PANDAS_HOLDS, "day", "price", series="day", **options)


WARNS = """
import sys, warnings
from pathlib import Path
sys.path.insert(0, {source!r})
import gestalt, pandas as pd

assert Path(gestalt.__file__).is_relative_to({source!r})
many = pd.DataFrame(
    [(i, i + j, str(j)) for i in range(3) for j in range(8)], columns=["x", "y", "s"]
)
with warnings.catch_warnings(record=True) as warned:
    warnings.simplefilter("always")
    gestalt.scatter(many, "x", "y", series="s")
print(warned[0].filename)
"""


def test_a_warning_names_the_callers_file_however_gestalt_was_imported(tmp_path: Path) -> None:
    source = Path(gestalt.__file__).parents[1].as_posix()  # forward slashes on Windows too
    script = tmp_path / "caller.py"
    script.write_text(WARNS.format(source=source), encoding="utf-8")

    ran = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, check=True)

    assert ran.stdout.strip() == str(script)
