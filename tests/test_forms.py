"""What every Form shares: its call shape, and the column names it draws."""

import inspect
import re
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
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

    with pytest.raises(ValueError, match=r"'b\\\\c' holds a backslash, which Vega-Lite"):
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

    with pytest.raises(ValueError, match=re.escape(f"{refusal}; fill or drop them.")):
        WITH_SERIES[form]()


@pytest.mark.parametrize("form", ["bars", "dots", "histogram", "scatter"])
def test_small_multiples_without_a_series_is_refused(form: str) -> None:
    refusal = f"{form}() draws a Panel per series: small_multiples=True was given without series="

    with pytest.raises(ValueError, match=re.escape(f"{refusal}; pass series=.")):
        getattr(gestalt, form)(TABLE, *POSITIONAL[form], small_multiples=True)


@pytest.mark.parametrize("form", ["histogram", "lines", "scatter"])
def test_a_highlight_without_a_series_is_refused_in_one_wording(form: str) -> None:
    refusal = f"{form}() puts a series in Focus: highlight= was given without series="

    with pytest.raises(ValueError, match=re.escape(f"{refusal}; pass series=.")):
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
    with pytest.raises(ValueError, match=r"datetime\.date\(2030, 1, 1\) is not one of them"):
        gestalt.bars(AS_A_DATABASE_GIVES, "day", "price", highlight=date(2030, 1, 1))


@pytest.mark.parametrize(
    ("held", "kind"),
    [
        ([time(9), time(10), time(11)], "time"),
        ([UUID(int=1), UUID(int=2), UUID(int=3)], "UUID"),
        ([b"a", b"b", None], "bytes"),
        ([Decimal(1), 2, 3], "Decimal"),
        (pd.to_timedelta([1, 2, 3], unit="h"), "Timedelta"),
        (pd.Categorical(DAYS), "date"),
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

    with pytest.raises(ValueError, match=refusal):
        form(pd.DataFrame({"key": held, "price": [3.1, 5.25, 4.5]}), "key", "price")
