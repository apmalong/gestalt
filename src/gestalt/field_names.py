"""How a Form writes the names of its data's columns into Vega-Lite, so any name draws.

Vega-Lite reads a field as a path into nested data: ``.`` steps into an object and ``[ ]``
index it, so a column named ``sales.usd`` draws nothing unless its name is escaped. Altair reads
a ``:`` in its shorthand (``sales:Q``) as the start of a type. Titles and Vega expressions
(``datum["sales.usd"]``) read a name as written, and need nothing. The properties escaped are
those the Forms write a column into: an encoding channel's field or shorthand, and a fold or
groupby list.

What an Altair object holds is read here alone, from its private ``_kwds``: Altair has no public
way to read a channel as it was written.
"""

import re
from typing import Any, cast

import altair as alt
import pandas as pd
from altair.vegalite.v5.schema.channels import FieldChannelMixin

from gestalt.fields import field_type
from gestalt.theme import TopLevel

_TYPES = {"Q": "quantitative", "N": "nominal", "O": "ordinal", "T": "temporal"}
"""The types Altair's shorthand puts after a field's name and a colon, as in ``sales:Q``, by
their code; the full name may be written too, as in ``sales:quantitative``."""

_FIELD_LISTS = ("fold", "groupby")
"""The transform properties that hold a list of fields."""


def escaped[C: TopLevel](chart: C) -> C:
    """A copy of ``chart`` whose columns are named so Vega-Lite reads them as written.

    Each name is escaped wherever it is read as a field, and given as a field rather than in
    Altair's shorthand. The chart's axis titles, legend titles and descriptions read as the column
    is named.
    """
    copy = cast(C, chart.copy(deep=True))
    columns = _columns(copy)
    escapes = {name: re.sub(r"([.\[\]])", r"\\\1", name) for name in columns}
    _escape(copy, escapes, columns)
    return copy


def _properties(node: object) -> object:
    """What ``node`` holds: an Altair object's properties, or ``node`` itself."""
    return node._kwds if isinstance(node, alt.SchemaBase) else node


def names_a_field(channel: alt.SchemaBase) -> bool:
    """Whether ``channel`` encodes a field, given as one or in Altair's shorthand.

    It is read from what the channel holds: Altair cannot write every channel apart from its chart,
    whose data gives a field its type (#171).
    """
    held = _properties(channel)
    if not isinstance(held, dict):
        return False
    if held.get("field", alt.Undefined) is not alt.Undefined:
        return True
    shorthand = held.get("shorthand")
    return isinstance(shorthand, str) and "field" in alt.utils.parse_shorthand(shorthand)


def _columns(node: object) -> dict[str, pd.Series]:
    """Each column of every DataFrame ``node`` draws, wherever its layers keep them, by name."""
    held = _properties(node)
    if isinstance(held, pd.DataFrame):
        return {str(name): held[name] for name in held.columns}
    children = held.values() if isinstance(held, dict) else held if isinstance(held, list) else []
    return {name: column for child in children for name, column in _columns(child).items()}


def _escape(node: object, escapes: dict[str, str], columns: dict[str, pd.Series]) -> None:
    """Write each column ``node`` reads as a field as its name in ``escapes``, in place.

    That covers every column read by anything in ``node``. A channel's shorthand becomes its field
    and type.
    """
    held = _properties(node)
    if isinstance(held, list):
        for item in held:
            _escape(item, escapes, columns)
        return
    if not isinstance(held, dict):
        return
    column = None
    for key, value in list(held.items()):
        value = value.to_dict() if isinstance(value, alt.FieldName) else value
        if key == "shorthand" and (named := _named(value, escapes)) is not None:
            column, kind = named
            held["shorthand"] = alt.Undefined
            held["field"] = escapes[column]
            if "type" in held and held["type"] is alt.Undefined:
                held["type"] = kind or field_type(columns[column])
        elif key == "field" and isinstance(value, str) and value in escapes:
            column = value
            held["field"] = escapes[column]
        elif key in _FIELD_LISTS and isinstance(value, list):
            held[key] = [escapes.get(v, v) if isinstance(v, str) else v for v in value]
        elif not isinstance(value, pd.DataFrame):
            _escape(value, escapes, columns)
    if column is not None and escapes[column] != column and isinstance(node, FieldChannelMixin):
        _title_as_written(held, column)
        _sort_by_domain(held)


def _named(shorthand: object, escapes: dict[str, str]) -> tuple[str, str | None] | None:
    """The column Altair's ``shorthand`` names, and its type if it gives one.

    ``None`` for shorthand that names no column, such as ``count()``.
    """
    if not isinstance(shorthand, str):
        return None
    if shorthand in escapes:
        return shorthand, None
    name, _, kind = shorthand.rpartition(":")
    kind = _TYPES.get(kind, kind)
    return (name, kind) if name in escapes and kind in _TYPES.values() else None


def _title_as_written(channel: dict[str, Any], column: str) -> None:
    """Title a channel whose field is escaped with its column as written.

    A channel with a title of its own keeps it. Vega-Lite reads the escaped field back for a screen
    reader, but titles an axis or legend with it escaped. A channel that aggregates, bins or takes a
    time unit keeps the title Vega-Lite gives it.
    """
    derived = ("aggregate", "bin", "timeUnit", "title")
    if "title" in channel and all(channel.get(k, alt.Undefined) is alt.Undefined for k in derived):
        channel["title"] = column


def _sort_by_domain(channel: dict[str, Any]) -> None:
    """Make the list that orders a channel's escaped field its scale's domain too.

    Vega-Lite 5 and 6 drop the order a ``sort`` list gives an escaped field, but keep a domain's. A
    channel with no scale (a facet's) is left as it is.
    """
    order, scale = channel.get("sort"), channel.get("scale")
    if isinstance(order, alt.SortArray):
        order = order.to_dict()
    if not isinstance(order, list) or "scale" not in channel or scale is None:
        return
    if scale is alt.Undefined:
        channel["scale"] = alt.Scale(domain=order)
    elif isinstance(scale, dict):
        scale.setdefault("domain", order)
    elif scale.domain is alt.Undefined:
        scale.domain = order
