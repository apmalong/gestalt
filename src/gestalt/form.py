"""What every Form does with the chart it builds: verify it, and fall back or refuse (ADR 0006)."""

import warnings
from typing import Any, Literal

import altair as alt
import pandas as pd
from pandas.api import types

from gestalt.check import Problem, check

WIDTHS = (390, 1280)
"""The container widths every Form is checked at: a phone and a desktop."""


class FallbackWarning(UserWarning):
    """A Form drew a Fallback in place of the chart asked for; the message says why."""


def verified[C: alt.TopLevelMixin, F: alt.TopLevelMixin](
    chart: C, refusal: str, fallback: F | None = None, instead: str = ""
) -> C | F:
    """``chart`` if it passes ``check()`` at ``WIDTHS``; else ``fallback``, with a
    ``FallbackWarning`` that gives ``refusal`` and ``instead``, if the fallback passes; else a
    ``ValueError`` with ``refusal``. Both messages end with what ``check()`` found."""
    problems = check(chart, widths=WIDTHS)
    if not problems:
        return chart
    found = f"{refusal} check() found: {_described(problems)}."
    if fallback is not None and not check(fallback, widths=WIDTHS):
        warnings.warn(f"{found} {instead}", FallbackWarning, stacklevel=3)
        return fallback
    raise ValueError(found)


def _described(problems: list[Problem]) -> str:
    """Each distinct rule broken, with what it involves, at most three."""
    seen = dict.fromkeys(f"{p.rule} ({', '.join(p.items)})" for p in problems)
    return "; ".join(list(seen)[:3])


def require_columns(form: str, data: pd.DataFrame, fields: list[str]) -> None:
    """Refuse a field that is not a column of ``data``."""
    for field in fields:
        if field not in data.columns:
            columns = ", ".join(map(str, data.columns))
            raise ValueError(
                f"{form}() draws columns of the data: {field!r} is not one of {columns}."
            )


def require_one_row_per(form: str, data: pd.DataFrame, keys: list[str]) -> None:
    """Refuse data with several rows for one value of ``keys``: a Form draws the data as given."""
    repeats = int(data.duplicated(keys).sum())
    if repeats:
        raise ValueError(
            f"{form}() draws one row per {' and '.join(keys)}: {repeats} rows repeat one; "
            "aggregate first."
        )


Type = Literal["temporal", "quantitative", "nominal"]


def field_type(column: pd.Series) -> Type:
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
