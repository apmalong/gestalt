"""What a Form reads from the table it is given.

That is the columns it draws, their types, their order, whether it can draw them at all, and which
of their values ``highlight=`` puts in Focus.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal

import numpy as np
import pandas as pd
from pandas.api import types

from gestalt.errors import GestaltError

FormName = Literal["lines", "bars", "dots", "scatter", "slope", "histogram", "bullet"]
"""The name of each Form: its function's, the one its messages start with and its Spec is tagged
with."""
FieldType = Literal["temporal", "quantitative", "nominal"]
Value = str | int | float | bool | date | Decimal
"""One value of a column, as a Form's ``highlight=`` names it (a date as a ``date``,
``datetime`` or ``pd.Timestamp``)."""


@dataclass(frozen=True)
class Table:
    """What a Form that takes a ``series`` was asked to draw, its columns and its series checked."""

    form: FormName
    data: pd.DataFrame
    """The columns the Form draws, a series of dates written as names."""
    highlight: Value | Sequence[Value] | None
    """``highlight=`` as given, its dates written as the series' are."""

    def focus(self, field: str, values: list[Any]) -> list[Any] | None:
        """The ``values`` of ``field`` in Focus, in their order; ``None`` without a Focus."""
        if self.highlight is None:
            return None
        return highlighted(self.form, self.highlight, values, field)


def read_table(
    form: FormName,
    data: pd.DataFrame,
    axes: list[str],
    series: str | None,
    highlight: Value | Sequence[Value] | None,
    *,
    names_series: bool = False,
    small_multiples: bool = False,
    multiples_only: bool = False,
) -> Table:
    """The table ``form`` draws: the columns on its ``axes`` and its ``series``.

    They are read and refused in the one order every such Form shares. ``names_series`` is for a
    Form whose Focus is always a series, ``small_multiples`` for one that needs a series to draw
    them, and ``multiples_only`` for one that draws a series no other way (``require_series``).
    """
    data = drawn_columns(form, data, axes if series is None else [*axes, series])
    require_series(
        form,
        series,
        highlight=highlight if names_series else None,
        small_multiples=small_multiples,
        multiples_only=multiples_only,
    )
    require_series_values(form, data, series)
    return Table(form, *dates_as_names(data, series, highlight, axes))


def drawn_columns(form: FormName, data: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    """The columns of ``data`` that ``form`` draws, its ``fields``, read ``as_drawn``.

    A Spec holds no other column, so one no chart asked for can neither break it nor travel in it
    (ADR 0015). A field that is not a column of ``data``, whose name holds a backslash, or whose
    values a Spec cannot hold is refused.
    """
    for field in fields:
        if field not in data.columns:
            columns = ", ".join(map(str, data.columns))
            raise GestaltError(
                f"{form}() draws columns of the data: {field!r} is not one; pick from {columns}."
            )
        if "\\" in field:
            raise GestaltError(
                f"{form}() draws columns of the data: {field!r} holds a backslash, which "
                "Vega-Lite cannot read in a column name; rename the column."
            )
    drawn = as_drawn(data[list(dict.fromkeys(fields))])
    for field in drawn.columns:
        unreadable = _unreadable(drawn[field])
        if unreadable is not None:
            raise GestaltError(
                f"{form}() draws text, numbers and dates: {field!r} holds a value of type "
                f"{unreadable}; convert it to one of them."
            )
    return drawn


_DATES = ("date", "datetime", "datetime64")
"""What pandas calls the kinds of dates it can hold."""


def as_drawn(data: pd.DataFrame) -> pd.DataFrame:
    """``data`` with its Python dates as pandas dates, and its ``Decimal`` numbers as floats.

    Databases and Parquet give both, and pandas holds them as objects, whose type a Form cannot
    tell. A categorical of dates is read as its dates, too.
    """
    read = data.copy()
    for name in data.columns:
        kind = types.infer_dtype(data[name])
        if isinstance(data[name].dtype, pd.CategoricalDtype):
            if types.infer_dtype(data[name].cat.categories) in _DATES:
                read[name] = pd.to_datetime(data[name].astype(object))
        elif kind in ("date", "datetime"):
            read[name] = pd.to_datetime(data[name])
        elif kind == "decimal":
            read[name] = data[name].astype(float)
    return read


def _unreadable(column: pd.Series) -> str | None:
    """The type of the first value of ``column`` that a Spec's JSON has no way to write.

    ``None`` when it can write them all.
    """
    if isinstance(column.dtype, pd.CategoricalDtype):
        column = pd.Series(column.cat.categories)
    if types.is_numeric_dtype(column) or types.is_datetime64_any_dtype(column):
        return None
    if isinstance(column.dtype, pd.StringDtype):
        return None
    written = (str, int, float, np.number, np.bool_)
    return next((type(v).__name__ for v in column.dropna() if not isinstance(v, written)), None)


def require_numbers(form: FormName, data: pd.DataFrame, fields: list[str]) -> None:
    """Refuse a field that the Form draws as a quantity but that does not hold numbers."""
    for field in fields:
        if field_type(data[field]) != "quantitative":
            raise GestaltError(
                f"{form}() draws {field!r} as a quantity: its column holds {data[field].dtype}; "
                "convert it to numbers."
            )


def require_finite(form: FormName, does: str, data: pd.DataFrame, fields: list[str]) -> None:
    """Refuse a field of numbers that holds an infinity, which has no place on an axis.

    ``does`` is what the Form does with the values, such as "counts".
    """
    for field in fields:
        if np.isinf(data[field]).any():
            raise GestaltError(
                f"{form}() {does} finite values: {field!r} holds an infinity; drop it from the "
                "data."
            )


def require_series(
    form: FormName,
    series: str | None,
    *,
    highlight: object = None,
    small_multiples: bool = False,
    multiples_only: bool = False,
) -> None:
    """Refuse arguments that need a ``series`` without one, or a ``series`` a Form cannot draw.

    Without a ``series``, refuse a ``highlight`` (for a Form whose Focus is a series) or
    ``small_multiples=True`` (for a Form that draws a Panel per series); and, for a Form that draws
    a series only as small multiples (``multiples_only``), a ``series`` without
    ``small_multiples=True``.
    """
    if series is not None:
        if multiples_only and not small_multiples:
            raise GestaltError(
                f"{form}() draws a series only as small multiples: series= was given without "
                "small_multiples=True; pass small_multiples=True."
            )
        return
    if highlight is not None:
        raise GestaltError(
            f"{form}() puts a series in Focus: highlight= was given without series=; pass series=."
        )
    if small_multiples:
        raise GestaltError(
            f"{form}() draws a Panel per series: small_multiples=True was given without series=; "
            "pass series=."
        )


def require_series_values(form: FormName, data: pd.DataFrame, series: str | None) -> None:
    """Refuse a ``series`` column holding missing values: a series is named by its value."""
    missing = 0 if series is None else int(data[series].isna().sum())
    if missing:
        values = "value" if missing == 1 else "values"
        raise GestaltError(
            f"{form}() names each series by its value: series column {series!r} holds {missing} "
            f"missing {values}; fill or drop them."
        )


def dates_as_names(
    data: pd.DataFrame,
    series: str | None,
    highlight: Value | Sequence[Value] | None,
    axes: list[str],
) -> tuple[pd.DataFrame, Any]:
    """``data`` with a ``series`` of dates written as names, and ``highlight`` to match.

    A series is told apart by name, and Vega-Lite's scales of names match no date. A date at
    midnight is its day, 2026-01-01, and any other is its day and time (gestalt's own). Each is
    named by itself, whatever else the series holds, so a Dashboard finds the same date in each part
    (ADR 0013). A ``series`` that is also one of the ``axes`` stays dates, as its axis draws it.
    """
    if series is None or series in axes or field_type(data[series]) != "temporal":
        return data, highlight
    names = _names(data[series])
    zone = data[series].dt.tz

    def named(value: Any) -> Any:
        """The name of the date ``value``, or ``value`` itself if the series holds no such date."""
        held = _as_held(value)
        if not isinstance(held, pd.Timestamp):
            return value
        # A date without a zone falls in the column's.
        return names.get(held if held.tzinfo else held.tz_localize(zone), value)

    data = data.assign(**{series: data[series].map(names)})
    if isinstance(highlight, Sequence) and not isinstance(highlight, str):
        return data, [named(value) for value in highlight]
    return data, named(highlight)


def _names(dates: pd.Series) -> dict[Any, str]:
    """The name of each of ``dates``: its day, then its time unless it is midnight.

    The time is written to the minute or as much finer as it is. An hour a clock repeats would name
    two dates alike, so those ``dates`` are written in full, with their offsets.
    """
    moments = list(dates.drop_duplicates())
    names = {
        moment: str(moment.tz_localize(None)).removesuffix(" 00:00:00").removesuffix(":00")
        for moment in moments
    }
    if len(set(names.values())) < len(moments):
        return {moment: moment.isoformat(sep=" ") for moment in moments}
    return names


def require_one_row_per(form: FormName, data: pd.DataFrame, keys: list[str]) -> None:
    """Refuse data with several rows for one value of ``keys``: a Form draws the data as given."""
    repeats = int(data.duplicated(keys).sum())
    if repeats:
        raise GestaltError(
            f"{form}() draws one row per {' and '.join(keys)}: {repeats} rows repeat one; "
            "aggregate first."
        )


def highlighted(
    form: FormName, highlight: Value | Sequence[Value], values: list[Any], field: str
) -> list[Any]:
    """The ``values`` of ``field`` that ``highlight`` names, in their order.

    An empty list or a value not among them is refused.
    """
    given: list[Any] = (
        list(highlight)
        if isinstance(highlight, Sequence) and not isinstance(highlight, str)
        else [highlight]
    )
    wanted = [_as_held(value) for value in given]
    if not wanted:
        raise GestaltError(f"{form}() highlights values of {field!r}: the list is empty; name one.")
    for named, value in zip(given, wanted, strict=True):
        if value not in values:
            raise GestaltError(
                f"{form}() highlights values of {field!r}: {named!r} is not one of them; "
                f"pick from {', '.join(map(str, values))}."
            )
    return [value for value in values if value in wanted]


def _as_held(value: Any) -> Any:
    """``value`` as a column ``as_drawn`` holds it.

    A date is held as pandas', at midnight if it has no time, a ``Decimal`` as a float, a numpy
    scalar as Python's own.
    """
    if isinstance(value, date | np.datetime64):
        return pd.Timestamp(value)
    if isinstance(value, Decimal):
        return float(value)
    return value.item() if hasattr(value, "item") else value


def by_median(data: pd.DataFrame, names: str, values: str) -> list[Any]:
    """The ``names`` in order of their median ``values``, largest first.

    The median is a name's own value when it has one row (Cleveland, *Visualizing Data*, 1993,
    orders a dot plot's rows by median).
    """
    medians = data.groupby(names, sort=False, observed=True)[values].median()
    return list(medians.sort_values(ascending=False, kind="stable").index)


def field_type(column: pd.Series) -> FieldType:
    """A column's Vega-Lite type, from its dtype.

    Dates are temporal, numbers quantitative, and anything else nominal.
    """
    if types.is_datetime64_any_dtype(column):
        return "temporal"
    if types.is_numeric_dtype(column) and not types.is_bool_dtype(column):
        return "quantitative"
    return "nominal"


def is_ordered(column: pd.Series) -> bool:
    """Whether ``column`` is a categorical that says its categories have an order."""
    return isinstance(column.dtype, pd.CategoricalDtype) and bool(column.cat.ordered)


def categories(column: pd.Series) -> list[Any]:
    """A category column's values in order: a categorical's own, else as the data gives them."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        return list(column.cat.categories)
    return list(column.drop_duplicates())
