"""What a Form reads from the columns it is given: their types, their order, and whether it can
draw them at all."""

from typing import Any, Literal

import pandas as pd
from pandas.api import types

FieldType = Literal["temporal", "quantitative", "nominal"]


def require_columns(form: str, data: pd.DataFrame, fields: list[str]) -> None:
    """Refuse a field that is not a column of ``data``."""
    for field in fields:
        if field not in data.columns:
            columns = ", ".join(map(str, data.columns))
            raise ValueError(
                f"{form}() draws columns of the data: {field!r} is not one; pick from {columns}."
            )


def require_numbers(form: str, data: pd.DataFrame, fields: list[str]) -> None:
    """Refuse a field that the Form draws as a quantity but that does not hold numbers."""
    for field in fields:
        if field_type(data[field]) != "quantitative":
            raise ValueError(
                f"{form}() draws {field!r} as a quantity: its column holds {data[field].dtype}; "
                "convert it to numbers."
            )


def require_one_row_per(form: str, data: pd.DataFrame, keys: list[str]) -> None:
    """Refuse data with several rows for one value of ``keys``: a Form draws the data as given."""
    repeats = int(data.duplicated(keys).sum())
    if repeats:
        raise ValueError(
            f"{form}() draws one row per {' and '.join(keys)}: {repeats} rows repeat one; "
            "aggregate first."
        )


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
