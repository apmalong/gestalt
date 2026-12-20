"""The ``gestalt`` command line: one Command per Form, reading a table on stdin and writing the
chart's Spec, one line of self-contained Vega-Lite JSON, on stdout (ADR 0012).

Each Command's flags are read from its Form's signature, so a new Form gets its Command with no
code here: a parameter becomes a flag of the same name (``small_multiples`` is
``--small-multiples``), ``x`` and ``y`` included; a parameter without a default is a required
flag; a ``bool`` is a switch; a list is a repeated flag. A value of the data, such as
``--highlight 2027``, takes the type of the column it names before the Form sees it. stderr
carries the messages the Python API gives. The exit code is 0 when a chart was drawn (a
``FallbackWarning`` goes to stderr), 1 when gestalt refused, and 2 when the Command was misused.
A Command reads nothing but its arguments and stdin, and asks nothing of the network.
"""

import argparse
import collections.abc
import inspect
import json
import sys
import types
import warnings
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, BinaryIO, TextIO, get_args, get_origin

import altair as alt
import pandas as pd

import gestalt
from gestalt.fields import field_type

Form = Callable[..., alt.TopLevelMixin]

REFUSED, MISUSED = 1, 2
"""The exit codes when gestalt refused, and when the Command was misused (argparse's own)."""


def forms() -> dict[str, Form]:
    """Every Form gestalt exports, by name: the functions whose first parameter is ``data``."""
    return {
        name: export
        for name in gestalt.__all__
        if inspect.isfunction(export := getattr(gestalt, name))
        and next(iter(inspect.signature(export).parameters), None) == "data"
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``gestalt`` command with ``argv`` (``sys.argv[1:]`` when ``None``)."""
    arguments = vars(_parser().parse_args(argv))
    form: Form = arguments.pop("form")
    dark: bool = arguments.pop("dark")
    active = alt.theme.active
    gestalt.use_theme(dark=dark)
    try:
        data = _read_table(sys.stdin.buffer)
        typed = _typed(form, arguments, data)
        with warnings.catch_warnings(record=True) as warned:
            warnings.simplefilter("always")
            drawn = form(data, **typed).to_dict()
    except ValueError as refusal:
        _write(sys.stderr, str(refusal))
        return REFUSED
    finally:
        alt.theme.enable(active)
    for warning in warned:
        _write(sys.stderr, str(warning.message))
    _write(sys.stdout, json.dumps(drawn, separators=(",", ":")))
    return 0


def _typed(form: Form, arguments: dict[str, Any], data: pd.DataFrame) -> dict[str, Any]:
    """``arguments`` with each value given for a parameter that takes the data's values (such as
    ``highlight``) in the type of the column it names: the series, or else the axis of names or
    dates, ``y`` then ``x``. A value takes the type of the first of those columns that holds it,
    or else of the first column, so a value that matches nothing gets the Form's own refusal."""
    columns = _named_columns(arguments, data)
    typed = dict(arguments)
    for parameter in inspect.signature(form).parameters.values():
        given = arguments.get(parameter.name)
        if _takes_values(parameter.annotation) and isinstance(given, list) and columns:
            typed[parameter.name] = [_in_type(value, columns) for value in given]
    return typed


def _named_columns(arguments: dict[str, Any], data: pd.DataFrame) -> list[pd.Series]:
    """The columns a value of the data can name: the series, or else the axes that hold names or
    dates rather than numbers, ``y`` then ``x`` (both, if both hold numbers)."""
    if arguments.get("series") in data.columns:
        return [data[arguments["series"]]]
    axes = [data[arguments[a]] for a in "yx" if arguments.get(a) in data.columns]
    names = [axis for axis in axes if field_type(axis) != "quantitative"]
    return names or axes


def _takes_values(annotation: Any) -> bool:
    """Whether ``annotation`` takes the data's values rather than a column's name: it allows a
    date, alone or in a union or a list."""
    parts = get_args(annotation) or (annotation,)
    return any(
        part is datetime or (part is not annotation and _takes_values(part)) for part in parts
    )


def _in_type(value: str, columns: list[pd.Series]) -> Any:
    """``value`` in the type of the first of ``columns`` that holds it, or else of the first."""
    for column in columns:
        converted = _as(value, column)
        if converted is not None and converted in set(column.dropna().tolist()):
            return converted
    converted = _as(value, columns[0])
    return value if converted is None else converted


def _as(value: str, column: pd.Series) -> Any:
    """``value`` in the type of ``column``'s values, or ``None`` if it cannot take it."""
    if isinstance(column.dtype, pd.CategoricalDtype):
        return _as(value, pd.Series(column.cat.categories))
    try:
        if pd.api.types.is_bool_dtype(column):
            return {"true": True, "false": False}.get(value.lower())
        if pd.api.types.is_integer_dtype(column):
            return int(value)
        if pd.api.types.is_float_dtype(column):
            return float(value)
        if pd.api.types.is_datetime64_any_dtype(column):
            return pd.Timestamp(value)
    except ValueError:
        return None
    return value


def _read_table(stdin: BinaryIO) -> pd.DataFrame:
    """The CSV table on ``stdin``, read as UTF-8 whatever the platform's code page, its ISO 8601
    dates read as dates; a table that cannot be read is refused."""
    refusal = "gestalt reads a CSV table on stdin"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", pd.errors.ParserWarning)
            table = pd.read_csv(stdin, encoding="utf-8", index_col=False)
    except pd.errors.EmptyDataError:
        raise ValueError(f"{refusal}: stdin was empty; pipe a table in.") from None
    except UnicodeDecodeError:
        raise ValueError(
            f"{refusal} in UTF-8: it holds bytes that are not UTF-8; save the table as UTF-8."
        ) from None
    except (pd.errors.ParserError, pd.errors.ParserWarning):
        raise ValueError(
            f"{refusal}: a row holds more fields than the header names; fix the table."
        ) from None
    return _with_dates(table)


def _with_dates(table: pd.DataFrame) -> pd.DataFrame:
    """``table`` with each column of text whose every value is an ISO 8601 date or time read as
    dates, since a CSV carries no types. Only ISO 8601 is read, so ``01/02/2026`` (January or
    February) is never guessed."""
    dates = {}
    for name in table.columns:
        column = table[name]
        if pd.api.types.is_string_dtype(column) and column.notna().any():
            try:
                dates[name] = pd.to_datetime(column, format="ISO8601")
            except (ValueError, TypeError):
                continue
    return table.assign(**dates)


def _write(stream: TextIO, line: str) -> None:
    """Write ``line`` to ``stream`` as UTF-8, ended by ``\\n``, whatever the platform's code page
    and line ending."""
    stream.buffer.write(f"{line}\n".encode())
    stream.flush()


def _parser() -> argparse.ArgumentParser:
    """The ``gestalt`` parser: a sub-command per Form."""
    parser = argparse.ArgumentParser(
        prog="gestalt", description="Draw a chart that follows the research, as a Spec."
    )
    commands = parser.add_subparsers(title="commands", required=True, metavar="COMMAND")
    for name, form in forms().items():
        summary = (inspect.getdoc(form) or "").split("\n\n")[0].replace("\n", " ")
        summary = summary.replace("``", "")
        command = commands.add_parser(
            name, help=summary, description=f"{summary} Reads a CSV table on stdin."
        )
        command.set_defaults(form=form)
        for parameter in list(inspect.signature(form).parameters.values())[1:]:
            _add_flag(command, parameter)
        command.add_argument("--dark", action="store_true", help="draw for a dark background")
    return parser


def _add_flag(command: argparse.ArgumentParser, parameter: inspect.Parameter) -> None:
    """The flag of one of a Form's parameters."""
    flag = "--" + parameter.name.replace("_", "-")
    if parameter.annotation is bool:
        command.add_argument(flag, dest=parameter.name, action="store_true")
        return
    required = parameter.default is inspect.Parameter.empty
    settings: dict[str, Any] = {
        "dest": parameter.name,
        "required": required,
        "default": None if required else parameter.default,
    }
    if _is_list(parameter.annotation):
        settings |= {"action": "append", "help": "repeat for each value"}
    command.add_argument(flag, **settings)


def _is_list(annotation: Any) -> bool:
    """Whether ``annotation`` takes a list of values: a ``Sequence[...]``, alone or in a union."""
    parts = get_args(annotation) if isinstance(annotation, types.UnionType) else (annotation,)
    return any(get_origin(part) is collections.abc.Sequence for part in parts)
