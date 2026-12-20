"""How a Form writes the names of its data's columns into Vega-Lite, so any name draws.

Vega-Lite reads a field as a path into nested data: ``.`` steps into an object and ``[ ]``
index it, so a column named ``sales.usd`` draws nothing unless its name is escaped. Altair reads
a ``:`` in its shorthand (``sales:Q``) as the start of a type. Titles and Vega expressions
(``datum["sales.usd"]``) read a name as written, and need nothing.
"""

import re
from typing import Any, cast

import altair as alt
import pandas as pd

from gestalt.theme import TopLevel

_TYPES = {"Q": "quantitative", "N": "nominal", "O": "ordinal", "T": "temporal"}
"""The type codes Altair's shorthand puts after a field's name and a colon, as in ``sales:Q``."""

_LISTS = ("fold", "groupby")
"""The transform properties that list fields."""


def escaped[C: TopLevel](chart: C) -> C:
    """A copy of ``chart`` in which each column of its data is named so Vega-Lite reads it as
    written: escaped wherever it is read as a field, and given as a field rather than in Altair's
    shorthand. Its axis titles, legend titles and descriptions read as the column is named."""
    copy = cast(C, chart.copy(deep=True))
    _escape(copy, {str(c): re.sub(r"([.\[\]])", r"\\\1", str(c)) for c in _columns(copy)})
    return copy


def _columns(node: object) -> list[Any]:
    """The columns of every DataFrame ``node`` draws, wherever its layers keep them."""
    if isinstance(node, pd.DataFrame):
        return list(node.columns)
    if isinstance(node, alt.SchemaBase):
        node = node._kwds
    if isinstance(node, dict):
        node = list(node.values())
    if isinstance(node, list):
        return [column for item in node for column in _columns(item)]
    return []


def _escape(node: object, fields: dict[str, str]) -> None:
    """Write, in place, each column that ``node`` or anything in it reads as a field as its
    escaped name in ``fields``."""
    properties = node._kwds if isinstance(node, alt.SchemaBase) else node
    if isinstance(properties, list):
        for item in properties:
            _escape(item, fields)
        return
    if not isinstance(properties, dict):
        return
    column = None
    for key, value in list(properties.items()):
        value = value.to_dict() if isinstance(value, alt.FieldName) else value
        if key == "shorthand" and (named := _named(value, fields)) is not None:
            column, kind = named
            properties["shorthand"] = alt.Undefined
            properties["field"] = fields[column]
            if kind is not None:
                properties["type"] = _TYPES[kind]
        elif key == "field" and isinstance(value, str) and value in fields:
            column = value
            properties["field"] = fields[column]
        elif key in _LISTS and isinstance(value, list):
            properties[key] = [fields.get(v, v) if isinstance(v, str) else v for v in value]
        elif not isinstance(value, pd.DataFrame):
            _escape(value, fields)
    if column is not None and fields[column] != column:
        _keep_title(properties, column)
        _keep_sort(properties)


def _named(shorthand: object, fields: dict[str, str]) -> tuple[str, str | None] | None:
    """The column Altair's ``shorthand`` names, and its type code if it gives one; ``None`` for
    shorthand that names no column, such as ``count()``."""
    if not isinstance(shorthand, str):
        return None
    if shorthand in fields:
        return shorthand, None
    name, _, kind = shorthand.rpartition(":")
    return (name, kind) if name in fields and kind in _TYPES else None


def _keep_title(channel: dict[str, Any], column: str) -> None:
    """Title a channel whose field is escaped, and that has no title of its own, with its column
    as written: Vega-Lite reads the escaped field back for a screen reader, but titles an axis or
    legend with it escaped. A channel that aggregates, bins or takes a time unit keeps the title
    Vega-Lite gives it; a field outside a channel (one a sort orders by) takes none."""
    derived = ("aggregate", "bin", "timeUnit", "title")
    in_channel = "title" in channel or "type" in channel
    if in_channel and all(channel.get(key, alt.Undefined) is alt.Undefined for key in derived):
        channel["title"] = column


def _keep_sort(channel: dict[str, Any]) -> None:
    """Give a channel whose escaped field is ordered by a list of values that list as its scale's
    domain too: Vega-Lite 5 and 6 drop the order a ``sort`` list gives an escaped field, but keep
    a domain's."""
    order, scale = channel.get("sort"), channel.get("scale", alt.Undefined)
    if isinstance(order, alt.SortArray):
        order = order.to_dict()
    if not isinstance(order, list) or scale is None:
        return
    if scale is alt.Undefined:
        channel["scale"] = alt.Scale(domain=order)
    elif isinstance(scale, dict):
        scale.setdefault("domain", order)
    elif scale.domain is alt.Undefined:
        scale.domain = order
