"""What a Form reads from the table it is given: the columns it draws, their types, their order,
whether it can draw them at all, and which of their values ``highlight=`` puts in Focus."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any, Literal

import numpy as np
import pandas as pd
from pandas.api import types

FieldType = Literal["temporal", "quantitative", "nominal"]
Value = str | int | float | bool | date | Decimal
"""One value of a column, as a Form's ``highlight=`` names it (a date as a ``date``,
``datetime`` or ``pd.Timestamp``)."""


def drawn_columns(form: str, data: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    """The columns of ``data`` that ``form`` draws, its ``fields``, read ``as_drawn``: a Spec holds
    no other column, so one no chart asked for can neither break it nor travel in it (ADR 0015).
    A field that is not a column of ``data``, whose name holds a backslash, or whose values a Spec
    cannot hold is refused."""
    for field in fields:
        if field not in data.columns:
            columns = ", ".join(map(str, data.columns))
            raise ValueError(
                f"{form}() draws columns of the data: {field!r} is not one; pick from {columns}."
            )
        if "\\" in field:
            raise ValueError(
                f"{form}() draws columns of the data: {field!r} holds a backslash, which "
                "Vega-Lite cannot read in a column name; rename the column."
            )
    drawn = as_drawn(data[list(dict.fromkeys(fields))])
    for field in drawn.columns:
        unreadable = _unreadable(drawn[field])
        if unreadable is not None:
            raise ValueError(
                f"{form}() draws text, numbers and dates: {field!r} holds a value of type "
                f"{unreadable}; convert it to one of them."
            )
    return drawn


def as_drawn(data: pd.DataFrame) -> pd.DataFrame:
    """``data`` with each column of Python dates or datetimes read as pandas dates, and each of
    ``Decimal`` as floats: databases and Parquet give both, and pandas holds them as objects,
    whose type a Form cannot tell."""
    read = data.copy()
    for name in data.columns:
        kind = types.infer_dtype(data[name])
        if kind in ("date", "datetime"):
            read[name] = pd.to_datetime(data[name])
        elif kind == "decimal":
            read[name] = data[name].astype(float)
    return read


def _unreadable(column: pd.Series) -> str | None:
    """The type of the first value of ``column`` that a Spec's JSON has no way to write, or
    ``None`` when it can write them all."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        column = pd.Series(column.cat.categories)
    if types.is_numeric_dtype(column) or types.is_datetime64_any_dtype(column):
        return None
    if isinstance(column.dtype, pd.StringDtype):
        return None
    written = (str, int, float, np.number, np.bool_)
    return next((type(v).__name__ for v in column.dropna() if not isinstance(v, written)), None)


def require_numbers(form: str, data: pd.DataFrame, fields: list[str]) -> None:
    """Refuse a field that the Form draws as a quantity but that does not hold numbers."""
    for field in fields:
        if field_type(data[field]) != "quantitative":
            raise ValueError(
                f"{form}() draws {field!r} as a quantity: its column holds {data[field].dtype}; "
                "convert it to numbers."
            )


def require_series(
    form: str,
    series: str | None,
    *,
    highlight: object = None,
    small_multiples: bool = False,
    multiples_only: bool = False,
) -> None:
    """Refuse, without a ``series``, a ``highlight`` (for a Form whose Focus is a series) or
    ``small_multiples=True`` (for a Form that draws a Panel per series); and, for a Form that
    draws a series only as small multiples (``multiples_only``), a ``series`` without
    ``small_multiples=True``."""
    if series is not None:
        if multiples_only and not small_multiples:
            raise ValueError(
                f"{form}() draws a series only as small multiples: series= was given without "
                "small_multiples=True; pass small_multiples=True."
            )
        return
    if highlight is not None:
        raise ValueError(
            f"{form}() puts a series in Focus: highlight= was given without series=; pass series=."
        )
    if small_multiples:
        raise ValueError(
            f"{form}() draws a Panel per series: small_multiples=True was given without series=; "
            "pass series=."
        )


def require_series_values(form: str, data: pd.DataFrame, series: str | None) -> None:
    """Refuse a ``series`` column holding missing values: a series is named by its value."""
    missing = 0 if series is None else int(data[series].isna().sum())
    if missing:
        values = "value" if missing == 1 else "values"
        raise ValueError(
            f"{form}() names each series by its value: series column {series!r} holds {missing} "
            f"missing {values}; fill or drop them."
        )


def require_one_row_per(form: str, data: pd.DataFrame, keys: list[str]) -> None:
    """Refuse data with several rows for one value of ``keys``: a Form draws the data as given."""
    repeats = int(data.duplicated(keys).sum())
    if repeats:
        raise ValueError(
            f"{form}() draws one row per {' and '.join(keys)}: {repeats} rows repeat one; "
            "aggregate first."
        )


def highlighted(
    form: str, highlight: Value | Sequence[Value], values: list[Any], field: str
) -> list[Any]:
    """The ``values`` of ``field`` that ``highlight`` names, in their order; an empty list or a
    value not among them is refused."""
    given: list[Any] = (
        list(highlight)
        if isinstance(highlight, Sequence) and not isinstance(highlight, str)
        else [highlight]
    )
    wanted = [_as_held(value) for value in given]
    if not wanted:
        raise ValueError(f"{form}() highlights values of {field!r}: the list is empty; name one.")
    for named, value in zip(given, wanted, strict=True):
        if value not in values:
            raise ValueError(
                f"{form}() highlights values of {field!r}: {named!r} is not one of them; "
                f"pick from {', '.join(map(str, values))}."
            )
    return [value for value in values if value in wanted]


def _as_held(value: Any) -> Any:
    """``value`` as a column ``as_drawn`` holds it: a date alone at midnight, a ``Decimal`` as a
    float, a numpy scalar as Python's own."""
    if type(value) is date:
        return pd.Timestamp(value)
    if isinstance(value, Decimal):
        return float(value)
    return value.item() if hasattr(value, "item") else value


def by_median(data: pd.DataFrame, names: str, values: str) -> list[Any]:
    """The ``names`` in order of their median ``values``, largest first: a name's own value when
    it has one row (Cleveland, *Visualizing Data*, 1993, orders a dot plot's rows by median)."""
    medians = data.groupby(names, sort=False, observed=True)[values].median()
    return list(medians.sort_values(ascending=False, kind="stable").index)


def field_type(column: pd.Series) -> FieldType:
    """A column's Vega-Lite type, from its dtype: dates are temporal, numbers quantitative, and
    anything else nominal."""
    if types.is_datetime64_any_dtype(column):
        return "temporal"
    if types.is_numeric_dtype(column) and not types.is_bool_dtype(column):
        return "quantitative"
    return "nominal"


def categories(column: pd.Series) -> list[Any]:
    """A category column's values in order: a categorical's own, else as the data gives them."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        return list(column.cat.categories)
    return list(column.drop_duplicates())
